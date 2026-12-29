# CLA-676: Follow-through on CLA-643 (live and sharp integration for the all-sport booster engine, blueprint §4)

Claude Architect, worker 6, Dec 28 2026, 06:59–07:30 PT. Research, spec and prototype only. No orders, no RFQs, no daemons touched, no production code edited, nothing committed or pushed. No SQLite file was opened.

- **Parent:** `research/claude_architect/reports/cla-643_live_and_sharp_market_integration_4_blueprint_all_sport_boos.md` (CLA-643). Its gate is G0–G7, probability = tight Kalshi mid, and its shadow schema is `cla643.booster_engine.live.v1`.
- **What this brief does:** it re-tests CLA-643's open items on data CLA-643 did not use. The new inputs are 88 prewarm pool builds (Dec 26 19:19 PT to Dec 28 04:31 PT, 24,577 leg rows, 1,641 distinct legs). It also checks the F6 outlier and Sora item 2, and measures G1, G3 and G4 timing. From that it writes gate v2, a v2 shadow schema and promotion tests.
- **Scope:** NBA, NFL, NHL, NCAAF and MLB for live tickets. NCAAB appears only as the CLA-643 research lab and stays blocked on live tickets. The pools hold no MLB legs (off-season).
- **Holdout:** every **graded** row is from a game before Dec 27, 2026. The Dec 27–28 pool builds were read for **quotes only**: ask, bid, width, phase, labels and build metadata. No result, settlement or post-tip price path for any Dec 27+ game was used. All drift statistics use pregame rows only (lead ≥ 0).
- **What ran:** `python3 -c "print(1)"` needed approval in this runner, so every number comes from one-line jq passes. The exact bodies are in `CLA-676_scripts/README.md`. `cla676_gate_v2.py` is a desk-checked prototype that was **never executed**.

Roles: Devon (Builder) wrote gate v2 and the schema. Maya (Red-Team) audited each claim (§11). Sora's contrarian items are in §12.

---

## 1. Bottom line

1. **CLA-643's "zero placeable `*PROT` anchors" was a build-time artefact, not a supply problem.**
   - The 04:31 PT build had 0 placeable anchors (0 of 126 `*PROT` YES).
   - Of the 20 Dec 27 builds from 08:05 to 14:51 PT, 18 had **21–36 placeable anchors** (distinct players 21–35). The 12:43 and 12:50 builds dipped to 11–12.
   - Prior-day and overnight builds averaged **0.3 anchors per build** (1.4% of `*PROT` rows). Game-day builds averaged 21–30 per build (5.5–8.7%).
   - Almost all supply is NBA: 42 anchor players in the 08:00–15:00 window, against 3 for NFL. Across all 88 builds, ANCHOR rows were NBA 938 and NFL 30. The pool held no NHL, NCAAF or MLB `*PROT` floors at all.
   - **Rule:** judge anchor supply and build tickets from game-day builds after 08:00 PT. Do not raise an anchor-shortage alarm from a pre-dawn build. This agrees with CLA-673's finding that NBA anchors appear inside 12 h.
2. **Pregame Kalshi mids are quiet between 15-minute builds.**
   - Over 20,000+ consecutive-build pairs (median gap 15 min), the mean |Δmid| was 0.1–0.3¢ in every family and lead bucket.
   - No pregame pair moved 5¢. Moves of 2¢ or more were 0–2.1% of pairs, and the highest rate was in the last hour.
   - So G1's 60-second re-quote is hygiene, not an accuracy lever. That matches CLA-643 P3 (quote age null on tail totals).
3. **Holds for a wide quote are cheap and usually clear.**
   - `*PROT` YES legs held for width: 47 of 108 cleared to ANCHOR, median wait 48 min (75th percentile 295 min). The mid at release was +0.6¢ above the held mid.
   - Booster legs held for width: 27 of 35 cleared, median 662 min. These were overnight first quotes that tightened by morning, at +1.0¢.
   - Holding never cost price. It confirms CLA-643 §4.4: wide first quotes sit low.
4. **New defect: the pool's one-total-per-game dedupe churns the booster.**
   - Of 50 core games with team-total NO legs pregame, **30 switched their kept booster at least once**, with 77 switches in all.
   - At a switch the leg probability changed by 2.1¢ on average, and by 2¢ or more in 43% of switches.
   - 31 of 50 boosters that left the pool before tip were replaced by a sibling rung from the same game. None reappeared later.
   - Effect: the booster on a ticket depends on which build was read, duplicate and reuse checks across waves break, and post-mortem attribution becomes build-dependent.
   - **New gate G8:** dedupe with hysteresis, plus a booster lock per wave (§5).
5. **The book-stamp gap is unchanged, and the odds cache alternates.**
   - Production `prewarm_pool.py`, `tail_total_boosters.py` and `fast_parlay_placer.py` contain zero references to `last_update`.
   - 44 of 88 builds fetched odds; the others reused the cache. On Dec 27 `sharp_age_min` stayed under 20 min, but on the evening of Dec 26 it reached 261 min.
   - `consensus_total` was present on only 0–7 legs per build, so book moves cannot be measured from the pool.
   - Every team-leg `sharp_p` is derived (`odds_api_derived_team_total:main_X`, `odds_api_spreads:ml_margin_model`, `odds_api_totals:normal_shift_from_main_X`). It changed in 12–40% of 15-minute pairs while the Kalshi mid did not move.
   - G2 still fails closed on every leg.
6. **The pool's `injury_status` is not a news feed.**
   - It had 115 label transitions on `*PROT` legs across 88 builds and **zero transitions to Out or Doubtful**. The pool drops Out players upstream, and the label comes from the model file (CLA-649).
   - Of the transitions, 99 were "none"/"Day-To-Day" → "Not listed" churn. Mean Δmid was 0.5¢ or less.
   - G4 must read the ESPN status-event stream (CLA-114 parsers), never the pool label.
7. **G3 (adverse book move after the Kalshi quote) would bind rarely.**
   - In the NCAAB lab, Kalshi had absorbed the DraftKings move by the H quote (≥ 1 h before tip).
   - Only 1.8% of booster-band legs re-priced 2¢ or more against the leg between H and the last quote, and 3.2% moved 2¢ or more either way.
   - That meets CLA-643's F5 target (holds under 10% of candidates), measured in the lab only.
8. **The F6 outlier is stable in-sample but still not a rule.**
   - NCAAB NO Over with a DK move of exactly 1 point against the leg hit 0.969 vs 0.912. It held in both date halves (z 3.13 and 2.43) and in every mid band.
   - But it is isolated to a single move value: the −2 neighbour is z −1.11 and the 0 neighbour is z +0.04. It has no YES mirror (z 0.16), it uses a look-ahead close, and it is NCAAB only.
   - Core-sport transfer cannot be tested (7 NBA legs). It stays F6, research only.
9. **Sora item 2 ("news cuts variance") is null.**
   - Over 266 NBA games before Dec 27: games where one team had 30+ newly absent minutes showed residual SD 15.8 vs 18.4, but the MAD difference had z 0.76.
   - The Over tail was *more* common, not less: P(final ≥ close + 15) was 23.9% vs 18.1% (z 0.94), with a mean residual of +1.6.
   - No probability boost for tail-total NO after news. G4 stays hold-and-re-quote.
10. **Nothing here is promotable.**
    - 40 outcome-bearing looks were taken, all on pre-Dec 27 games, with 0 promotions.
    - The leg probability stays the tight current Kalshi mid. Every live and sharp input remains a BLOCK, HOLD or RANK signal, never a probability term.

---

## 2. What CLA-643 left open, and what this brief did

| CLA-643 item | Status before | This brief |
|---|---|---|
| §1.7 "no `*PROT` anchor placeable at 04:31" | single build | 88-build panel: build-time artefact (§4.1) |
| G1 quote hygiene ≤ 60 s | not measured | 15-min mid drift by family × lead (§4.2) |
| F3 hold/release cost | needs shadow rows | pool proxy: release rate, wait, Δmid (§4.3) |
| Booster identity across builds | not examined | dedupe churn defect, G8 (§4.4) |
| G2 book stamp | 171/171 missing | still missing in code and in all 88 builds; cache cadence measured (§4.5) |
| G4 news window source | ESPN events (CLA-114) | pool label shown unusable (§4.6) |
| F5 G3 hold rate | ops metric, untested | NCAAB lab estimate 1.8–3.2% (§4.7) |
| F6 P1 outlier | logged, z 3.96 | split-half, mid-band and exact-move robustness; core transfer check (§4.8) |
| Sora §13.2 news as a variance cut | hypothesis | executed on 266 NBA games: null (§4.9) |
| `cla643_booster_live_gate.py` | "desk-checked, unexecuted" | **not on disk.** `CLA-643_scripts/` holds only `README.md`, `nc643.jsonl`, `nba_news643.jsonl` and the shadow file; the p1–p6 JSON outputs listed in its §14 are also absent. v2 prototype written here (§6.2) |

---

## 3. Data

| Input | Rows | Window | Use |
|---|---|---|---|
| `data/prewarm_pool/pool_2026122*.json` (88 builds) | 24,577 leg rows, 1,641 legs | Dec 26 19:19 PT – Dec 28 04:31 PT | quotes only: anchor supply, drift, holds, dedupe, labels, cache cadence |
| `CLA-676_scripts/pool_panel.jsonl` → `panel_v.jsonl` | 24,577 | same | one row per leg per build, with the CLA-643 v1 verdict applied |
| `CLA-643_scripts/nc643.jsonl` | 7,246 NCAAB total legs, 697 games | Dec 3–23 | F6 robustness, G3 lab rate |
| `CLA-058_scripts/pg2.jsonl` × `CLA-078_scripts/nba_2027_ou.jsonl` → `CLA-676_scripts/nba_news_var.jsonl` | 266 NBA games | Oct 20 – Dec 26 | Sora item 2 |
| `CLA-670_scripts/j670_nba.jsonl` | 113 unique placed NBA team legs, 27 games | Dec | F6 core transfer check |

Panel composition, all builds:
- `prot_yes_floor` 16,160 rows; `spread_no` 3,943; `team_total_yes` 2,175; `team_total_no` 1,753; `moneyline_yes` 300; `tail_total_no` 226; `game_total_no` 20.
- Phase vs recomputed lead is consistent in this panel: "live" rows all have lead < 0, and pregame rows all have lead ≥ 0.
- `start_source`: `odds_api_commence` 23,903 rows; `kalshi_occurrence_datetime(unreliable)` 169; null 505. The 674 rows without a reliable start are the class that CLA-649 found running 3 h late.

---

## 4. Results

### 4.1 Anchor supply by build window (P7)

`*PROT` YES pregame rows. ANCHOR = v1 verdict: ask ≥ 0.96, width ≤ 4¢, `protected` true, pregame, not NCAAB, own status not Out/Doubtful.

| Build window (PT) relative to the leg's game day | Rows | Builds | Ask ≥ 96¢ | ANCHOR rate | Anchors per build | Mean width when ask ≥ 96¢ |
|---|---|---|---|---|---|---|
| Prior day / overnight | 2,023 | 82 | 8.2% | 1.4% | 0.3 | 5.2¢ |
| Game day before 09:00 (includes 04:31 Dec 28 = 0) | 1,936 | 5 | 8.3% | 5.5% | 21.4 | 4.5¢ |
| Game day 09:00–12:00 | 4,874 | 12 | 10.1% | 7.4% | 29.9 | 4.2¢ |
| Game day 12:00–15:00 | 4,123 | 12 | 11.7% | 7.4% | 25.4 | 4.3¢ |
| Game day 15:00+ | 1,948 | 21 | 15.9% | 8.7% | 8.0 | 4.2¢ |

Per-build counts on Dec 27, as (anchors, distinct players): 08:05 (25, 25), 09:05 (32, 31), 11:57 (36, 35), 12:43 (12, 12), 14:11 (33, 31), 15:12 (13, 13), 16:27 (5, 5), 18:05 (3, 3). After 18:05 there were 0–2 per build. The 04:31 Dec 28 build had 0.

By sport in the 08:00–15:00 window:

| Sport | `*PROT` rows | ANCHOR rows | Distinct anchor players | Ask ≥ 96¢ but wide | Under 96¢ |
|---|---|---|---|---|---|
| NBA | 8,883 | 748 | 42 | 329 | 7,806 |
| NFL | 2,312 | 23 | 3 | 42 | 2,247 |

Reading:
- Anchors appear once Kalshi makers tighten on game day. 04:31 PT is too early: `*PROT` floors at 96¢+ were still over 4¢ wide.
- The 96¢ rule removes about 88% of `*PROT` rows in every window. The supply that remains is roughly 25–35 NBA players per morning build, which is enough for 5–8 four-anchor tickets with varied players under the reuse cap of 3.
- The share of rows at ≥ 96¢ rises toward tip (8% → 16%), but the number of games still pregame falls after 15:00. The best build window for anchors is **09:00–14:30 PT** on NBA and NFL days.

### 4.2 Kalshi mid drift between consecutive builds (P8)

Pairs of consecutive builds of the same leg, both pregame, gap ≤ 30 min (median 14–16 min).

| Family | Lead | Pairs | Mean \|Δmid\| | ≥ 2¢ | ≥ 5¢ | v1 verdict flip | `sharp_p` changed |
|---|---|---|---|---|---|---|---|
| `*PROT` YES | 0–60 min | 2,050 | 0.003 | 1.8% | 0 | 4.1% | 1 / 36 |
| `*PROT` YES | 60–180 | 3,216 | 0.002 | 0.7% | 0 | 3.0% | — |
| `*PROT` YES | 180–360 | 4,123 | 0.002 | 0.9% | 0 | 2.7% | 29 / 95 |
| `*PROT` YES | 360+ | 4,412 | 0.001 | 0.2% | 0 | 1.0% | — |
| Tail/team-total NO | 0–60 | 95 | 0.002 | 2.1% | 0 | 1.1% | 38 / 95 |
| Tail/team-total NO | 60–180 | 164 | 0.001 | 1.2% | 0 | 0.6% | 40 / 164 |
| Tail/team-total NO | 180–360 | 193 | 0.001 | 0.5% | 0 | 0 | 55 / 192 |
| Tail/team-total NO | 360+ | 1,103 | 0.001 | 0.1% | 0 | 2.0% | 128 / 1,063 |
| Team-total YES floor | all | 1,765 | ≤ 0.002 | ≤ 0.2% | 0 | 0–2.2% | 322 / 1,735 |
| Alt-spread NO | all | 2,995 | 0.001 | ≤ 0.2% | 0 | 0–1.1% | 412 / 2,951 |

Reading:
- Pregame Kalshi mids barely move on a 15-minute grid. The last hour is the only place where 2¢ moves reach about 2%.
- Verdict flips (1–4%) come from asks crossing the 96¢ or 85¢ thresholds, mostly on `*PROT` in the last hour. That is why the placer must re-run the gate on the submit-time quote and not trust the build's verdict.
- The derived `sharp_p` moves far more often than the Kalshi mid (up to 40% of pairs in the last hour, against at most 2.1% for the mid). A derived number that moves when the market does not is noise or a model re-fit, not steam. It stays a logged flag.
- **Caveat (survivorship):** a leg whose ask leaves the pool's price band drops out and yields no pair. For boosters, most exits were dedupe replacements rather than price moves (§4.4: 31 of 50 replaced by a sibling, and 42 of 50 last seen at 85–98.5¢). For `*PROT`, 132 of 789 legs left before tip without a recorded reason, so the `*PROT` drift is a lower bound.

### 4.3 Hold → release (P9, proxy for F3)

The first build where a leg is HOLD (width > 4¢ or one-sided), followed to the first later build where it is ANCHOR/BOOSTER.

| Family | Held | Released | Median wait | 75th pct wait | Mean held mid / width | Mid at release − held mid | Never released |
|---|---|---|---|---|---|---|---|
| `*PROT` YES | 108 | 47 (44%) | 48 min | 295 min | 0.943 / 6.0¢ | **+0.6¢** | 46 still HOLD at last sighting, 15 fell under 96¢ (BLOCK) |
| Tail/team-total NO | 35 | 27 (77%) | 662 min | 766 min | 0.926 / 6.4¢ | **+1.0¢** | 8 still HOLD |

Holds cost nothing on price: released legs came back higher, and 15 `*PROT` holds turned into correct BLOCKs as the ask fell under 96¢. The long booster waits are overnight first quotes, which is why the first pool build of the evening never supplies boosters at a usable price.

### 4.4 Booster dedupe churn (P10, new defect)

`prewarm_pool.py` keeps at most one total or team-total per game. Its `dropped_detail` reads, for example, "max 1 total/team-total per game (26DEC27PHILAC); kept KXNBATEAMTOTAL-26DEC27PHILAC-PHI134". The kept leg changes between builds.

| Measure | Value |
|---|---|
| Core games with a pregame tail/team-total NO leg | 50 (NBA 19, NHL 18, NFL 11, NCAAF 2) |
| Games whose kept booster changed at least once | 30 (NBA 12, NFL 8, NHL 9, NCAAF 1) |
| Switches | 77 (NBA 34, NHL 24, NFL 18, NCAAF 1) |
| Mean \|Δ leg mid\| at a switch | 2.1¢ |
| Switches changing the leg mid by ≥ 2¢ | 43% |
| Eligible boosters that left the pool before tip | 43 of 79 eligible (50 including never-eligible) |
| Of the 50 that left: replaced by a same-game sibling in the next build | 31 |
| Of the 50: game had no team-total at all in the next build | 19 |
| Reappeared later | 0 |
| Last ask of the legs that left | 85–95¢: 12; 95–98.5¢: 30; above 98.5¢: 8. Mostly in band, and 31 were replaced by a sibling, so most exits were dedupe, not price |
| First build where a booster was eligible, median lead | 849 min (about 14 h) |

Why it matters for winning legs:
- **Booster accuracy:** a 2¢ swing in a 93–98¢ leg is a 30–50% swing in its miss probability. Which rung the ticket gets should be chosen by the engine (highest mid), not by build order.
- **Exposure:** the reuse cap and the per-unit dollar cap count exact contract-sides. When wave 2 reads a different build than wave 1, the same game's tail risk can sit on more tickets under two tickers without either cap firing. This is the same wave-duplicate exposure class as CLA-293.
- **Audit:** a post-mortem that joins the ticket to "the pool" gets different legs depending on the build time.

### 4.5 Book freshness inside the pool (P10b)

- 44 of 88 builds fetched odds (`sharp_info.fetched` 3–4 sports). The other 44 reused the cache, and the pattern alternates build by build.
- `sharp_age_min` (cache-file age, CLA-635) was 0 on fetched builds and 5–19 min on cache builds on Dec 27. On Dec 26 between 19:20 and 21:50 PT it reached 111–261 min.
- `consensus_total` was present on 0–7 legs per build. A book move therefore cannot be computed from the pool: the lead-lag pass found only about 185 usable pairs, almost all flat.
- Team-leg `sharp_source` is derived in every case (§1.5). Only 185 prop rows carried a book-derived `sharp_p` (`odds_api_props:one_sided_over_hold_adj`).
- `grep -c last_update` over `prewarm_pool.py`, `tail_total_boosters.py` and `fast_parlay_placer.py` returns 0 for each file.

So G2 (`book_last_update` present and ≤ 600 s, or ≤ 180 s in the last hour) has no input anywhere in production. It must keep failing closed (HOLD), and G3 cannot run. An interim `sharp_age_min ≤ 20` may be logged as `F_CACHE_FRESH_PROXY`, but it must never count as a pass.

### 4.6 Pool injury label vs news (P11)

`*PROT` YES legs, consecutive pregame builds where `injury_status` changed:

| From → to | n | Mean Δmid same build | Mean Δmid next build | Verdict changed |
|---|---|---|---|---|
| none → Not listed | 79 | −0.1¢ | 0.0¢ | 6 |
| Day-To-Day → Not listed | 20 | −0.2¢ | +0.1¢ | 2 |
| Not listed → Day-To-Day | 9 | +0.1¢ | +0.2¢ | 0 |
| none → Day-To-Day | 4 | +0.5¢ | 0.0¢ | 0 |
| Active → none | 2 | −0.3¢ | −0.3¢ | 0 |
| none → Active | 1 | +1.0¢ | −1.0¢ | 1 |

There were no transitions to Out or Doubtful. The pool's `dropped.injury_out` counter removes Out players before output (0 at the 12:08 build), and CLA-650 showed the prewarm injury gate fails open when the status is None. The label flips are format churn between label sources. None of them moved the Kalshi mid, so none of them is news.

### 4.7 G3 hold rate in the NCAAB lab (P12, F5 estimate)

Booster band from CLA-643 (H mid ≥ 0.85, H and Last width ≤ 5¢, H ≥ 1 h before tip; 3,379 legs). Kalshi re-pricing between the H quote and the last pre-tip quote, by aligned DraftKings open→close move:

| DK move vs the leg | n | Mean (Last − H) | Last ≤ H − 2¢ | Last ≥ H + 2¢ | Hit − H mid | Hit − Last mid |
|---|---|---|---|---|---|---|
| ≥ 2 against | 941 | −0.2¢ | 4.5% | 0.7% | −1.4 pp | −1.2 pp |
| 0–2 against | 530 | −0.1¢ | 1.1% | 1.1% | +3.3 pp | +3.3 pp |
| flat | 524 | 0.0¢ | 1.1% | 1.1% | −1.5 pp | −1.5 pp |
| toward | 1,384 | +0.2¢ | 0.5% | 2.0% | −0.1 pp | −0.2 pp |

Most of the book move was already in the H mid. A real-time G3 evaluated at H would have held legs that later re-priced on about **1.8%** of candidates (moves against the leg) and **3.2%** for a move of 2¢ or more either way. That is well under CLA-643's F5 target of 10%. Hit − Last equals Hit − H in every row, so re-quoting changes the price and not the accuracy, as CLA-643 and CLA-670 found.

### 4.8 F6 outlier robustness (P13)

NCAAB NO Over, booster band. The "cell" is −2 < aligned move ≤ −1.

| Split | Cell | n | Games | Hit | H mid | z (game-clustered) |
|---|---|---|---|---|---|---|
| Dec 3–13 | in | 209 | 67 | 0.967 | 0.916 | **3.13** |
| Dec 3–13 | out | 865 | 320 | 0.908 | 0.910 | −0.16 |
| Dec 14–23 | in | 78 | 29 | 0.974 | 0.901 | **2.43** |
| Dec 14–23 | out | 524 | 186 | 0.893 | 0.904 | −0.45 |
| H mid 85–90¢ | in | 112 | 79 | 0.938 | 0.880 | 2.11 |
| H mid 90–95¢ | in | 124 | 77 | 0.984 | 0.919 | 4.63 |
| H mid 95¢+ | in | 51 | 28 | 1.000 | 0.964 | 4.83 |

By exact aligned move (cells with ≥ 40 legs):

| Move | −4 | −3 | −2 | **−1** | 0 | +1 | +2 | +3 | +4 |
|---|---|---|---|---|---|---|---|---|---|
| n | 117 | 172 | 220 | **287** | 256 | 234 | 148 | 106 | 61 |
| Hit | 0.940 | 0.895 | 0.859 | **0.969** | 0.910 | 0.923 | 0.851 | 0.953 | 0.967 |
| H mid | 0.892 | 0.898 | 0.902 | **0.912** | 0.909 | 0.913 | 0.917 | 0.915 | 0.925 |
| z | 1.24 | −0.07 | −1.11 | **3.96** | 0.04 | 0.44 | −1.20 | 1.32 | 1.21 |
| Mean close distance from rung | 20.2 | 20.9 | 21.5 | 22.8 | 22.5 | 23.4 | 24.5 | 24.0 | 26.0 |

Verdict:
- The cell is stable across date halves and mid bands. Holm across CLA-643's 15 P1 cells still passes in-sample: two-sided p ≈ 7.5e-5, × 15 ≈ 0.0011.
- It is also a **single integer move value**, flanked by z −1.11 and +0.04. Close distance does not explain it (22.8 vs 21.5–22.5 next door), it has no YES mirror (z 0.16 in CLA-643), and the move uses the look-ahead close.
- A real mechanism (Sora's small-move reversion) would not stop at exactly one point. This looks more like an NCAAB-specific line-shading or data artefact.
- **Core transfer:** CLA-670's placed NBA total NO legs with a one-point adverse move number 7 (6 of 7 hit vs ask 0.869). Nothing can be read from that.
- F6 stays a research shadow cell (NCAAB is blocked live). It needs post-holdout NCAAB data and an NBA/NHL/NFL team-total quote log before anyone reads it again.

### 4.9 Sora item 2: news as a variance cut (P14)

266 NBA games, Oct 20 – Dec 26, with both teams in `pg2` (schedule-based absences) and an ESPN pickcenter total (close proxy, not audited against a book). Residual r = final total − closing total. Absence classes use `vnew`, the prior-10 minutes of players newly absent since the team's previous game.

| Class | Games | Mean r | SD r | Mean \|r\| (SE) | P(r ≥ +15) | P(r ≤ −15) | P(\|r\| ≥ 20) | Mean close |
|---|---|---|---|---|---|---|---|---|
| No new absence (< 10 min both teams) | 83 | 0.0 | 18.4 | 14.09 (1.29) | 18.1% | 18.1% | 24.1% | 225.1 |
| Some (≥ 10 min combined, no team ≥ 30) | 91 | +0.3 | 17.6 | 14.45 (1.05) | 23.1% | 24.2% | 22.0% | 225.5 |
| Big (one team ≥ 30 newly absent min) | 92 | +1.6 | 15.8 | 12.87 (0.96) | 23.9% | 12.0% | 19.6% | 223.7 |

- The dispersion difference (big vs none) has z 0.76, so it is null.
- The Over tail after big news is 23.9% vs 18.1% (z 0.94). The Under tail is 12.0% vs 18.1% (z −1.13).
- The sign runs **against** Sora's idea for NO Over: after a key absence, the close tends to over-adjust down (mean r +1.6), which makes an Over tail no less likely.
- No news-based boost for tail-total NO. News remains a G4 hold-and-re-quote trigger only.

---

## 5. Gate v2 (deltas from CLA-643 v1)

The principle is unchanged: **BLOCK** what breaks a standing order or a measured leak; **HOLD** until a fresh, tight re-quote post-dates new information; **RANK** by current mid; **never** add steam, news, age or label terms to `p_leg`.

| Gate | v1 (CLA-643) | v2 change | Evidence |
|---|---|---|---|
| G0 compliance | core sport, not NCAAB; `*PROT` YES with `protected` true and ask ≥ 0.96; no NO leg on YES-only series; pregame; reuse < 3; unit < $10.00, at the cap switch player and never use a tighter rung | **Recompute `live_started` at submit** from Odds API `commence_time` (or Kalshi status), never from the pool's `phase` or a `kalshi_occurrence_datetime(unreliable)` start | CLA-649/651/673/674; 674 panel rows without a reliable start |
| G1 quote hygiene | two-sided, width ≤ 4¢, quote ≤ 60 s | unchanged; re-run the whole gate on the submit-time quote, because 1–4% of verdicts flip per 15 min near tip | §4.2 |
| **G1b build window (new, HOLD, anchors)** | — | evaluate `*PROT` anchor supply only from game-day builds at or after **08:00 PT**. Before that, return `H_TOO_EARLY_FOR_ANCHOR` and do not alarm | §4.1: 0.3 vs 21–30 anchors per build |
| G2 book stamp | `book_last_update` present, ≤ 600 s (≤ 180 s in last hour); cache mtime does not count | unchanged and still fail-closed. Add flag `F_CACHE_FRESH_PROXY` when `sharp_age_min` ≤ 20; it is never a pass | §4.5: no `last_update` in code or pool |
| G3 adverse book move | NBA 2.0, NCAAF 2.0, NFL 1.5, NHL 0.25, MLB 0.5 after the Kalshi stamp → re-quote | unchanged; expected to bind on about 2–3% of candidates | §4.7 |
| G4 news window | 20+ min player Out within 20 min and quote older than stamp + 20 min | **source = ESPN status-event stream** (CLA-114 `ev` parser), not `injury_status` in the pool. Own-player status for `*PROT` also from the event stream; if it is missing → `H_NO_STATUS_SOURCE` (fail closed, CLA-650) | §4.6 |
| G5 NHL goalies | both confirmed | unchanged | — |
| G6 live lane | shadow, tail-total NO only, state ≤ 60 s, NHL PP freeze | unchanged | — |
| G7 RFQ | re-quote after each booster; drop below 0.97 credit or if the best maker leaves | unchanged | — |
| **G8 booster identity (new, RANK + LOCK)** | — | (a) one booster per game, chosen as the eligible tail/team-total NO with the **highest mid**, then narrowest width, then ticker; (b) **hysteresis:** keep the incumbent unless it fails a gate, or the challenger's mid ≥ incumbent + 1¢; (c) **wave lock:** booster ids are fixed at wave start, and later waves count exposure per **game**, not per ticker | §4.4 |

Probability: `p_leg = mid` of the submit-time Kalshi quote, unchanged.

---

## 6. Prototype

### 6.1 Pseudocode (changes in **bold**)

```
build_wave(slate, stake_dollars, n_tickets, ladder, now):
  pool   = prewarm_pool(slate)                                # GET-only
  if anchor_window_open(now, slate) is False:                 # G1b
      log H_TOO_EARLY_FOR_ANCHOR; return []                   # no alarm
  book   = odds_api.featured(slate, keep=["last_update"])     # G2 input; absent today -> HOLD
  news   = espn.status_events(slate)                          # G4 input, not pool labels
  inc    = load_incumbent_boosters(slate)                     # G8 state, per game_key
  for leg in pool:
      q = kalshi.orderbook(leg)                               # <= 60 s
      leg.live_started = now >= odds_api.commence(leg.game)   # G0 recompute
      v = gate_leg_v2(leg, q, book, news, exposure, now)
      shadow.write(v.row())                                   # schema v2
  boosters = choose_booster_per_game(eligible boosters, inc, hysteresis=0.01)   # G8
  lock(boosters, wave_id)
  tickets = assemble(anchors by mid with distinct players, reuse cap 3, unit cap $10.00,
                     boosters from games not on the ticket, RFQ credit >= 0.97)
  audit.snapshot(tickets, shadow rows, all maker quotes)      # immutable; no --skip-audit
  return tickets                                              # placement only on Blaine's request
```

### 6.2 Python port (unexecuted)

`CLA-676_scripts/cla676_gate_v2.py` contains `family`, `verdict_v1` (parity with the jq stage below), `gate_leg_v2`, `anchor_window_open`, `choose_booster_per_game` (G8 hysteresis), `HoldTracker` (F3 hold/release pairs) and `shadow_row_v2`. Python needed approval in this runner, so it was **never executed**. The parity targets for a first run are the counts in §4.1–4.4 (for example 1,164 BOOSTER rows, 968 ANCHOR rows, 77 dedupe switches).

### 6.3 jq stage as run (v1 verdict on every pool row)

The full body is in the scripts README under "Stage V". It reproduces the CLA-643 shadow gate per row (fam, mid, block, hold, verdict). Totals over the 88 builds: ANCHOR 968, BLOCK (`*PROT`) 13,293, HOLD (`*PROT`) 643, BOOSTER 1,164, HOLD (booster family) 570, FILLER 1,668, SHADOW 3,197, plus HOLD (alt spread) 150 and HOLD (YES floor) 460.

---

## 7. Feature definitions added in v2

| Feature | Definition | Unit |
|---|---|---|
| `build_id`, `build_fetched` | pool `generated_pt`; `sharp_info.fetched` > 0 | str, bool |
| `game_day_pt` | Pacific date of the leg's game from the ticker date token (`26DEC27…` → 2026-12-27) | date |
| `anchor_window_open` | build PT date = `game_day_pt` and build PT hour ≥ 8 | bool |
| `start_reliable` | `start_source` = `odds_api_commence` | bool |
| `live_started_submit` | submit time ≥ Odds API `commence_time` (fallback: Kalshi market status not open) | bool |
| `status_source` | `espn_event` or `pool_label`; G4 and the `*PROT` own-status block accept only `espn_event` | enum |
| `booster_incumbent` | ticker-side kept for this `game_key` in the previous build or wave | str |
| `booster_switch` | chosen booster ≠ incumbent | bool |
| `switch_dmid` | mid(chosen) − mid(incumbent) at the switch | probability |
| `hold_start_ts`, `release_ts`, `hold_wait_min`, `release_dmid` | first HOLD build; first later ELIGIBLE build; difference; mid(release) − mid(hold) | epoch, min, probability |
| `verdict_flip_15m` | the v1/v2 verdict differs from the previous build ≤ 30 min earlier | bool |

All CLA-643 v1 features (§6 there) carry over unchanged.

---

## 8. Shadow-output schema `cla676.booster_engine.live.v2`

One JSON line per leg per evaluation. It contains every `cla643.booster_engine.live.v1` field plus:

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla676.booster_engine.live.v2` |
| `build_id`, `build_fetched`, `sharp_age_min` | str, bool, float | `sharp_age_min` logged as cache age only |
| `game_day_pt`, `anchor_window_open` | date, bool | G1b |
| `start_source`, `start_reliable`, `live_started_submit` | str, bool, bool | G0 recompute |
| `status_source`, `own_status_evt`, `news_open`, `news_stamp` | enum, str, bool, epoch | G4 from ESPN events |
| `booster_incumbent`, `booster_switch`, `switch_dmid`, `wave_id`, `wave_locked` | str, bool, float, str, bool | G8 |
| `hold_start_ts`, `release_ts`, `hold_wait_min`, `release_dmid` | epoch, epoch, float, float | F3 |
| `verdict_flip_15m` | bool | ops |
| `flag` additions | [str] | `F_CACHE_FRESH_PROXY`, `F_START_UNRELIABLE`, `F_LABEL_ONLY_STATUS`, `F_DEDUPE_SWITCH` |
| `hold` additions | [str] | `H_TOO_EARLY_FOR_ANCHOR`, `H_NO_STATUS_SOURCE` |
| `p_leg` | float | = submit-time mid; never adjusted |
| `outcome`, `graded_ts` | 0/1, epoch | post-mortem job only, holdout-allowed dates only |

---

## 9. Impact by brief priority

| Priority | What changes | Why |
|---|---|---|
| **Protected star floors** | Build anchor tickets from 09:00–14:30 PT game-day builds (NBA supplied 97% of ANCHOR rows). Keep ask ≥ 96¢, width ≤ 4¢, `protected` true. Own-player status from ESPN events only | §4.1, §4.6; `*PROT` under 96¢ stays the largest leak (CLA-296, CLA-635) |
| **Right-tail breakouts** | No change. The pool's price floor (0.85) excludes 20–50¢ legs; CLA-640/670 rules (stale-quote and news blocks, no live chase) stand | — |
| **Independent tail-total/spread boosters** | G8 dedupe hysteresis and wave lock; pick the highest-mid rung per game; G3 expected to bind on about 2–3%; no news boost (§4.9); alt-spread NO stays shadow | §4.4, §4.7, §4.9 |
| **Dabble 16-leg accuracy** | Leg probability = power-devigged **book rung** price with `book_last_update` ≤ 15 min. Never the pool's derived `sharp_p`, which moves on 12–40% of 15-min pairs without the market. Exactly 16 legs or no slip; NHL slips wait for the ~2:30 PM PT goalie/injury report. F4 (Dabble lag vs sharp move) remains untestable: `data/dabble_board` ends Nov 14 | §4.2, §4.5 |
| **Combo multiplier efficiency** | Unchanged from CLA-643 §10: one booster per game, re-quote after each add, drop under 0.97 credit, flag 99¢+. G8 stops the same game's tail being added twice under two tickers across waves | §4.4 |
| **Pre-bet / post-mortem audit** | The snapshot carries `build_id`, `booster_incumbent`, `wave_locked`, `status_source` and `start_reliable`. The post-mortem joins by `game_key` as well as ticker, and grades F3 hold/release pairs | §4.4, §8 |

Stakes in dollars throughout: unit cap $10.00 per player or game per wave, as in CLA-643. Placement only on Blaine's request, with his stake, and never while the research-only override is in force.

---

## 10. Promotion criteria and forward tests

Standing gates for any change to live tickets: forward t ≥ 3.0 on unique legs, clustered by game; Brier not worse than the mid; every version in the multiple-testing ledger; one untouched holdout; Blaine's explicit yes. **The Dec 27 hard override (research only) is in force.** Nothing here goes into live code until Blaine lifts it.

| Test | Hypothesis | Data | Pass rule |
|---|---|---|---|
| F1 (carried) | Core tail-total NO at 85–98.5¢ hits above its mid | tracker logging of core team-market Kalshi quotes with book stamps | ≥ 300 unique legs, ≥ 15 slates, hit − mid t ≥ 3.0, Brier ≤ mid |
| F3 (now measurable) | Released holds hit their release mid | v2 shadow hold/release pairs + outcomes | \|hit − release mid\| t < 2; median `*PROT` wait < 60 min (pool proxy: 48) |
| F5 (lab estimate done) | G3 holds < 10% of booster candidates | v2 shadow | ops; lab 1.8–3.2% |
| F6 (carried) | NCAAB NO Over, 1-point adverse move, out of sample | NCAAB totals after the holdout opens; core team-total quotes | research only; t ≥ 3.0 after Holm, *and* adjacent move values (−2, 0) not opposite-signed |
| **F7 (new)** | G8 hysteresis does not lower booster accuracy vs "latest build wins" | v2 rows with `booster_switch` | chosen-booster hit − mid ≥ latest-build booster hit − mid − 1 pp (ops/safety, not alpha) |
| **F8 (new)** | G1b loses no anchors placeable before 08:00 that disappear later | v2 rows with `anchor_window_open` false | < 5% of eligible anchor players seen only before 08:00 PT |
| **F9 (new)** | News does not move the tail-total NO hit rate given the post-news mid | core team-total NO legs with ESPN 30+ min Out events | \|hit − post-news mid\| t < 2 confirms hold-only; otherwise reopen |

**Ledger entry for this brief:**
- Outcome-bearing looks, all pre-Dec 27: P12 4 cells, P13 19 cells (10 date-half and mid-band cells + 9 exact-move cells), P14 3 tests, F6 transfer 14 cells. Total **40**.
- Quote-only operational cells (no outcomes): P7 5 + 2, P8 20, P9 2, P10 1, P11 6. Not hypothesis tests.
- **0 promotions.** The one |z| ≥ 3 family (F6) stays a shadow research cell.

---

## 11. Maya's red-team notes

1. **Quote-only panel, one slate day.** The 88 builds cover essentially one game day (Dec 27) plus the evenings around it. Anchor supply depends on the slate: Dec 27 was an NBA plus NFL Sunday. A night with only NHL may supply no anchors at any hour, since no NHL `*PROT` floors were in the pool. Re-measure on the next five slates before fixing 08:00 PT as a constant.
2. **Survivorship in drift.** Legs that leave the pool's price band produce no pairs. For boosters, most exits were dedupe, not price (8 of 50 were last seen above 98.5¢ and may be price exits). For `*PROT`, 132 exits are unexplained, so the drift table is a lower bound for that family.
3. **Hold/release has no outcome.** "+0.6¢ at release" says holding did not cost price. It says nothing about accuracy at release. That is F3, which needs v2 shadow rows plus post-holdout grading.
4. **F6 robustness is not independence.** Both halves and all mid bands come from the same 287 legs and 96 games that CLA-643 already looked at. Holm is applied in-sample, after the cell was singled out. The isolated single-value pattern is the stronger argument, and it argues against a rule.
5. **News variance uses a schedule proxy.** `vnew` measures absence relative to the team's previous game, not news timing, and the ESPN pickcenter total is an unaudited close. A cleaner test (F9) joins ESPN event stamps to Kalshi team-total quotes, which do not exist for core sports yet.
6. **G3 lab rate is NCAAB.** Core sports may re-price more slowly (CLA-114: 10–20 min on news). The 1.8–3.2% estimate is an NCAAB number until F5 runs on core shadow rows.
7. **Missing parent files.** CLA-643's port and its p1–p6 JSON outputs are not on disk. Its numbers can be re-derived from the README bodies and `nc643.jsonl`. P1 F6 cells re-derived here match CLA-643 exactly (n 287, hit 0.969, H 0.912, z 3.96).

---

## 12. Sora's contrarian items (for `research/dreamer/CONTRARIAN_BACKLOG.md`)

1. **Dedupe churn as a free diversification lever.** The pool flips between same-game rungs whose mids differ by about 2¢. Instead of locking to one, a multi-ticket wave could *deliberately* spread across different games' boosters, never sibling rungs. That lowers the chance that a single game's tail decides several tickets. Test: simulate wave-level ruin probability with game-level tail correlation 1 vs per-game diversification, on CLA-305 wave allocations (pre-Dec 27).
2. **Close over-adjustment after absences as an Over-tail *risk* signal.** Mean residual +1.6 after big absences, with the Over tail at 23.9% vs 18.1%. If Kalshi team-total tails anchor to the book close, a NO Over booster placed after a star absence could be slightly over-priced. Mirror: YES floors on the depleted team's *opponent*. Two-sided test once core team-total quotes are logged (F9).
3. **Maker tightening as a clock.** Anchors appear between 08:00 and 09:00 PT. If makers tighten on a schedule rather than on information, the first tight quote of the morning may be the stalest relative to overnight news. Test: first-tight-quote mid vs the T−3 h mid on `*PROT` floors (CLA-638 path extract, pre-Dec 27), split by whether ESPN news landed overnight.

---

## 13. Files

All under `research/claude_architect/reports/CLA-676_scripts/`:

| File | Contents |
|---|---|
| `README.md` | Every program body as run, inputs and check values |
| `pool_panel.jsonl` | 24,577 rows: one per leg per pool build (quotes and labels only) |
| `panel_v.jsonl` | the same rows with the CLA-643 v1 verdict (fam, mid, blk, hld, v) |
| `nba_news_var.jsonl` | 266 NBA games: close, final, residual, new-absence minutes |
| `cla676_gate_v2.py` | Python port of gate v2, G8 and the hold tracker (unexecuted) |
