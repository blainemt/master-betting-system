# CLA-572: Cross-sport transfer, harvest coverage

Claude Architect worker 5, December 28, 2026, from 02:33 AM PT. Research only: no bet, RFQ, order, database, production edit, daemon action or commit. Every input row is dated December 26, 2026 or earlier; nothing from the sealed December 27+ holdout was opened. Programs, outputs and check values are in `research/claude_architect/reports/CLA-572_scripts/README.md`. Every number comes from inline `jq` on extracts saved by earlier briefs. Python and DuckDB were not used; the prototype in §7 has not been executed.

Roles: **Devon** built the breadth and attention features and the walk-forward. **Maya** red-teamed them: multiple-testing count, overlap between panels, composition, split halves, and placebo-style family splits. **Sora** looked for the angle with the most room: moving "coverage" from the sport level down to the game and player level.

---

## 0. Bottom line

1. **At the sport level, "harvest coverage" cannot transfer: it is the sport label.** "Harvest coverage" is a status table of Reddit threads per subreddit (`research/discovery/reddit_alpha/catalog.md:98`). Three earlier briefs tested it as a sport-level coverage flag and all three found nothing (CLA-201, CLA-291, CLA-480). CLA-480 showed the flag is on for every NHL, NCAAB and NCAAF leg on every December date and off for every NBA and NFL leg. A sport-level coverage rule is therefore a sport rule. This brief does not re-test it.
2. **So the transfer has to happen inside each sport: how much coverage each game, team or player gets.** I built two pre-bet measures of this that can be computed for any sport:
   - **Game market breadth (GMB).** The number of distinct Kalshi markets the tracker logged for a game before tip, ranked into terciles within sport and date.
   - **Attention tier.** Whether either team is AP-ranked or both are power-conference teams (NCAAB, 2,757 ESPN games with DraftKings closes).
3. **Neither measure improves leg probability over the Kalshi mid, in any sport with data.**
   - GMB tercile offsets, fitted walk-forward over 16 test dates on 20,397 legs, change Brier by +0.00013 (worse). A low-versus-rest offset changes it by −0.00003, with a date t of 0.33.
   - At mid ≥ 0.85 the changes are +0.00006 and +0.00002.
   - The best sport cell is NCAAB low-breadth at −0.00013 (t 0.66). NHL gets worse.
   - NCAAB legs at mid ≥ 0.85 hit within 0.7 pp of the mid in every attention tier (HI −0.7, MID +0.1, LO +0.1).
4. **Thin coverage does not mean a worse market.** Low-breadth NCAAB spread and total legs missed 2.2 and 3.1 pp more than the rest relative to the mid (z −1.4 and −1.7). Both halves of December had the same sign, but a walk-forward offset for that cell made Brier worse (0.13639 against 0.13513). In the book data, low-attention NCAAB games have wider total residuals: SD 17.7 against 16.2, and 18.6% of games go more than 15 points over the total against 15.1%. The Kalshi mids already price this. LO-tier total legs sit within 1.7 pp of the mid on both sides.
5. **Two shadow leads were found, both after the fact, and neither survives the multiple-testing bar.** This brief made 136 looks, so the bar is |z| ≥ 3.56. Both leads point the opposite way to the coverage idea: legs did *better* where coverage was thinner or attention was higher.
   - **S572-1, NBA rebound NO ceilings in low-breadth games.** On tracked legs, 529 legs in 32 games hit 5.1 pp above the mid. The effect held in both halves (+2.6 and +4.0 pp against −0.9 and +0.9 for the rest). Walk-forward on its own cell, Brier went from 0.10144 to 0.09861, and legs at mid ≥ 0.85 hit 95.0% against a 90.6% mid (219 legs, 28 games). On placed legs, NBA ceiling NOs in low-breadth games hit 92.7% against an 88.6% mid (z 3.34), but 78% of those legs are the same tickers as the tracked panel. The 93 placed legs that are not in the tracker show +1.8 pp. Low breadth in NBA means fewer players listed (11.4 against 14.2 per game), not fewer rungs per player. **Player NO ceilings are a class the standing orders keep off live tickets ("no player NO ceiling traps").** So even if this lead held, it could only be a ranking or audit annotation for existing ceiling-type legs and the Dabble under side, never a reason to add ceilings.
   - **S572-2, NCAAB high-attention spread YES and total NO.** Spread YES: +10.3 pp over the mid (237 legs, 70 games, z 3.55; halves +10.6 and +9.8). Total NO: +4.7 pp (z 2.1). NCAAB stays excluded from live tickets, so this lead is research only.
6. **NFL, NCAAF and MLB have no pre-bet breadth panel** (the tracker extract covers NBA props, NCAAB game lines and NHL points). §3 gives the analog, data source, expected effect and test plan for each. The expected effect is near zero, because every sport tested so far has a calibrated mid.
7. **Zero promotions. No live behaviour changes until Blaine says yes.** The useful output is:
   - a coverage annotation (`cla572.cov.v1`) that the pre-bet and post-mortem audits can log at zero probability shift (§8);
   - two shadow leads with pre-registered forward tests (§9);
   - a closed verdict on the sport-level coverage flag in every sport.

---

## 1. What the topic is and what "transfer" means here

The catalog table at `catalog.md:98` counts threads, high-signal threads (score 12+) and threads with captured comments per subreddit. It is a status table for the research harvester, not a betting hypothesis. Earlier briefs made it testable:

| Brief | Form | Verdict |
|---|---|---|
| CLA-201 | Coverage-tier logit offset (HI = NBA/MLB, MID = NFL, THIN = NHL/NCAAB/NCAAF) | Null: Brier +0.00002 against the mid on 6,131 tracked 90%+ legs |
| CLA-291 | As-of sport flag (miss share ≥ 5% and coverage-to-miss ratio < 0.25) | Null: placed +0.48 pp (SE 1.36), tracked +0.35 pp (SE 0.72) |
| CLA-389 | Coverage veto as a leg-selection rule | CAPACITY_FAIL. It would delete the NHL half of the tail-total NO lead |
| CLA-480 | Post-mortem: would dropping flagged legs have rescued tickets? | Rescues 16 tickets against a random-drop null of 18.0. The flag equals sport identity |

Sport-level harvest facts, as of Dec 27 (CLA-291 stage A):

| Sport | Threads | High-signal | Latest dated thread in primary sub | Flags | Placed 90%+ legs | Hit / ask |
|---|---:|---:|---|---|---:|---|
| NBA | 938 | 81 | 2026-12-26 | UNREAD | 2,050 | 92.4 / 93.0 |
| NFL | 304 | 22 | 2026-05-05 | STALE, UNREAD | 228 | 93.4 / 93.8 |
| NHL | 185 | 4 | 2022-08-15 | UNDER_COVERED, STALE | 399 | 93.2 / 92.6 |
| NCAAB | 107 | 2 | 2026-12-23 | UNDER_COVERED | 276 | 90.9 / 92.5 |
| NCAAF | 80 | 0 | none | NO_COVERAGE, STALE | 30 | 83.3 / 91.7 |
| MLB | 1,204 | 148 | 2026-12-25 | UNREAD, IDLE | 0 | n/a |

The most under-covered sport we bet, NHL, is the one where our legs beat the ask. Coverage of discussion threads does not track leg accuracy.

**What can transfer.** The idea behind the table is that *the less a thing is covered, the more likely the price is wrong*. That idea applies to any unit with variation inside a sport: a game, a team or a player. For research threads it cannot be measured below the sport level (3,122 tagged threads, mostly off-season MLB; CLA-291 stage B), so I used two pre-bet proxies that exist across sports:

- **Market coverage: game market breadth (GMB).** Kalshi lists more player and alt-line markets for games with more interest and more active players. The tracker logs the listed markets before tip, so the count is known before the bet.
- **Media coverage: attention tier.** AP rank and conference tier for college sports. National TV or market size would be the pro-sport analog; that data is not on disk.

---

## 2. Data and conventions

| Source | Rows | Window | Use |
|---|---:|---|---|
| `CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 tracked legs (26,950 with a pre-tip mid, outcome and tight book) | Dec 3–26 | GMB, PMB and calibration panel (NBA props, NCAAB game lines, NHL points) |
| `CLA-473_scripts/pl473.jsonl` | 9,481 placed ticket-legs; 4,545 unique legs with a mid and bid ≥ 30c | Dec 3–26 | placed-leg check |
| `CLA-044_scripts/analysis_2027.jsonl` | 2,757 NCAAB games (2,234 D1 rows used) | Nov 1 – Dec 23 | attention tier, DraftKings close, finals |
| `CLA-291_scripts/stage_a_sport_20261227.json` | 6 sports | as of Dec 27 | sport-level harvest table |

Conventions:
- **The leg probability is the last pre-tip mid** (`lm`). This is the standing finding (CLA-103, CLA-274) and the baseline every arm must beat.
- Mids are clipped to [0.005, 0.995] before logits.
- **GMB** = distinct tickers for the game token (the second dash-separated part of the ticker) in the tracker panel.
  - **GMB tercile `gq`** is ranked within sport × date, weighted by legs: 1 is low and 3 is high.
  - The ranking is done within the date, so slate size and the tracker's growth over the month cannot create the split.
- **PMB** (player menu breadth) = distinct stat series for a player token in the game.
- **Attention tier** (NCAAB): **HI** if either team is AP-ranked or both are in power conferences; **LO** if both are low-major (`tier == "L"`); **MID** otherwise.
- Standard errors are clustered by game. Walk-forward offsets are refitted for each test date on all earlier dates (Newton, 5 steps), starting from the 6th date. Brier is scored on test dates only.
- Halves: Dec 3–14 and Dec 15–26 for the tracker. For the NCAAB attention split the cut is Dec 13; for the two S572-2 cells this puts 525 legs in the first half and 246 in the second.

---

## 3. Sport-by-sport transfer map

| Sport | Coverage analog (pre-bet) | Data on disk | Executed here | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|---|
| **NBA** | GMB = listed player-prop markets per game; PMB = stat series per player; national-TV flag | Tracker panel (12,865 legs, 112 games); placed legs; no TV schedule | Yes: GMB, PMB and placed legs | Pooled ≈ 0; one cell positive (S572-1, rebound NO ceilings in low-breadth games) | Forward-test S572-1 on Dec 27+ slates once Blaine unseals them; add an injury-count join to test whether low breadth means players out |
| **NCAAB** | GMB = spread and total rungs per game; attention tier (rank, conference); book `lined` flag | Tracker (11,919 legs, 707 games); ESPN/DK table (2,757 games) | Yes: GMB, attention against DK and against the Kalshi mid | ≈ 0 at 85c+. Low-attention totals have fatter tails in the book data, but Kalshi prices them | Research only (NCAAB is off live tickets). S572-2 forward test |
| **NHL** | GMB = player-points markets per game; goalie-confirmation timing as a coverage-latency analog | Tracker (2,166 legs, 107 games, points only); placed legs | Yes: GMB, placed legs | ≈ 0. Low-breadth points NO −1.2 pp (z −0.45); the walk-forward gain is tiny | Re-run when SOG and goalie-saves markets enter the tracker. Add a confirmed-goalie timestamp feature (CLA-114 lag family) |
| **NFL** | GMB = player-prop markets per game; national window (SNF/MNF/TNF) as attention | Placed legs only (550, 16 games), with no tracker breadth; weekly CSVs for outcomes | No (no pre-bet breadth panel) | ≈ 0 expected. The mid has been calibrated in every NFL panel so far, and protected-floor misses are a late-season issue (CLA-105), not a coverage one | Add NFL series to the tracker export. Test GMB terciles within week; primetime vs Sunday-window split for `*PROT` floors |
| **NCAAF** | Attention tier = ranked or Power-4 vs Group-of-5; bowl-season opt-out coverage | `data/raw/cfb/summary` (ESPN), 6 placed legs | No (6 placed legs) | Unknown, sample too small. Opt-outs were priced in CLA-531 | Build a tier table from the ESPN summaries; test DK-close calibration by tier (as in §4.4) before any Kalshi test |
| **MLB** | GMB = K/hits/TB markets per game; national broadcast; lineup-confirmation timing | Specialist K/outs backtests; no Kalshi tracker panel; off-season | No (off-season, no Kalshi panel) | ≈ 0 expected. The coverage-rich sport in the harvest, so the mirror test (high coverage = sharper) is natural | When the 2027 season opens: GMB terciles on K-floor legs, with lineup-posted-before-pull as a coverage-latency feature |

---

## 4. Results

### 4.1 Calibration by game market breadth (`p2_cal_by_gq.jsonl`)

Hit minus mid, in percentage points, with the game-clustered SE.

| Sport | Band | Low GMB (n, games, gap ± SE) | Mid GMB | High GMB |
|---|---|---|---|---|
| NBA | all | 3,138 / 32 / **+0.5 ± 0.6** | 4,263 / 37 / +0.2 ± 0.6 | 5,464 / 43 / +0.6 ± 0.6 |
| NBA | mid ≥ .85 | 1,469 / +0.7 ± 0.7 | 1,971 / −0.4 ± 0.6 | 2,520 / +1.0 ± 0.6 |
| NBA | mid ≥ .90 | 778 / +0.2 ± 1.0 | 1,053 / −0.9 ± 0.8 | 1,414 / +0.4 ± 0.6 |
| NCAAB | all | 3,184 / 258 / **−1.6 ± 1.1** | 3,992 / 231 / +1.0 ± 1.0 | 4,743 / 218 / +1.2 ± 0.9 |
| NCAAB | mid ≥ .85 | 1,742 / −0.3 ± 0.9 | 2,264 / +0.6 ± 0.8 | 2,810 / −0.5 ± 0.8 |
| NCAAB | mid ≥ .90 | 1,136 / +0.1 ± 0.8 | 1,601 / +0.7 ± 0.7 | 2,084 / −0.4 ± 0.8 |
| NHL | all | 542 / 33 / **−1.2 ± 2.6** | 597 / 30 / +2.3 ± 1.9 | 1,027 / 44 / +1.4 ± 1.5 |
| NHL | mid ≥ .85 | 243 / −1.4 ± 2.7 | 291 / +1.7 ± 1.6 | 457 / +1.0 ± 1.8 |
| NHL | mid ≥ .90 | 109 / −1.3 ± 3.5 | 154 / **+3.3 ± 1.4** | 215 / +0.6 ± 2.1 |

There is no monotone breadth gradient in any sport. For NCAAB and NHL the low tercile is the weakest in the all-legs band, but the gap shrinks to within 1.4 pp of zero at the 85c+ prices we use. The one |z| > 2 cell (NHL mid tercile at 90c+, z 2.29) is in the middle tercile and has no mechanism.

### 4.2 Low breadth against the rest, within sport and family (`p3_lo_vs_rest_by_family.jsonl`)

| Sport | Family | Low (n, gap) | Rest (n, gap) | Diff (pp) | z | Halves, low − rest (H1, H2) |
|---|---|---|---|---:|---:|---|
| NBA | assists | 612, 0.0 | 1,868, +0.8 | −0.8 | −0.49 | −2.4, 0.0 |
| NBA | points | 823, −1.4 | 2,549, 0.0 | −1.4 | −0.92 | −0.8, −1.8 |
| NBA | **rebounds** | 894, **+3.4** | 2,745, +0.1 | **+3.4** | **3.19** | **+3.5, +3.1** |
| NBA | threes | 809, −0.3 | 2,565, +0.9 | −1.2 | −0.91 | −0.6, −1.8 |
| NCAAB | moneyline | 113, −2.8 | 270, +0.8 | −3.6 | −0.80 | −2.5, −6.1 |
| NCAAB | spread | 1,437, −1.3 | 3,939, +0.8 | −2.2 | −1.39 | −1.1, −4.0 |
| NCAAB | total | 1,634, −1.8 | 4,526, +1.3 | −3.1 | −1.66 | −1.6, −6.1 |
| NHL | points | 542, −1.2 | 1,624, +1.7 | −2.9 | −1.02 | −3.5, −0.8 |

For NBA rebounds, the effect sits entirely on the NO side: NO legs +5.1 pp (529 legs), YES legs +0.9 pp (365). On the rest of the panel the two sides are at +0.1 and −0.1.

**Maya's read:**
- The NCAAB and NHL low-breadth deficits all point the way the coverage idea predicts, but none reaches |z| 2.
- The NBA rebounds cell points the opposite way and is one cell of eight.
- Both are post hoc.

### 4.3 Walk-forward (`p4_wf_scores.jsonl`, `p6_wf_family_side.jsonl`)

Brier change against the mid; negative is better. The t column is the date-clustered t of the per-date Brier gain.

| Panel | n | Test dates | Brier (mid) | Sport offset | Sport × tercile | t | Sport × low/rest | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 20,397 | 16 | 0.12752 | +0.00001 | +0.00013 | −0.75 | −0.00003 | 0.33 |
| All, mid ≥ .85 | 10,350 | 16 | 0.07477 | +0.00001 | +0.00006 | −1.13 | +0.00002 | −0.53 |
| NBA | 10,599 | 13 | 0.13279 | −0.00001 | +0.00002 | −0.50 | 0.00000 | −0.14 |
| NCAAB | 8,382 | 14 | 0.12083 | +0.00001 | +0.00020 | −0.45 | −0.00013 | 0.66 |
| NHL | 1,416 | 10 | 0.12768 | +0.00012 | +0.00060 | −1.26 | +0.00030 | −0.80 |

Finer cells (sport × family × side × low/rest), walk-forward:

| Cell | n | Games | Hit | Mid | Brier mid | Brier offset |
|---|---:|---:|---:|---:|---:|---:|
| All legs | 20,397 | 671 | 83.4 | 82.9 | 0.12752 | 0.12793 (worse) |
| NBA rebound NO, low GMB | 457 | 28 | 88.2 | 82.7 | 0.10144 | **0.09861** |
| same, mid ≥ .85 | 219 | 28 | 95.0 | 90.6 | 0.04914 | **0.04760** |
| NCAAB, low GMB | 2,250 | 192 | 81.3 | 82.8 | 0.13513 | 0.13639 (worse) |
| NHL, low GMB | 341 | 21 | 81.2 | 82.3 | 0.14081 | 0.14047 |

A coverage offset of any granularity loses to the mid on the full panel. Applied to every cell, the fine version is worse by 0.00041, which is the cost of fitting many small cells. The only cell whose offset carries forward is the NBA rebound NO cell.

### 4.4 NCAAB attention tier (`b1_ncaab_attention_book.jsonl`, `b2_ncaab_attention_kalshi.jsonl`)

**Against the DraftKings close** (2,234 D1 games through Dec 23):

| Tier | Games | Fav win − devig p (pp) | ≈ SE | Total resid SD | SD / total | Over by 15+ | Under by 15+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| HI (ranked or P–P) | 410 | −4.5 (323 with ML) | 2.3 | 16.2 | 0.106 | 15.1% | 19.3% |
| MID | 1,037 | +0.8 | 1.1 | 16.2 | 0.109 | 17.5% | 18.0% |
| LO (both low-major) | 787 | −1.9 | 1.6 | 17.7 | 0.120 | 18.6% | 19.4% |

Low-attention games have about 13% wider total residuals relative to the total. The over-by-15 rate differs by 3.5 pp (z ≈ 1.6), so a NO Over-(total+15) booster would hit about 81% in LO games against about 85% in HI games. High-attention favourites won 4.5 pp less than the proportional devig implied (z ≈ −2.0). That is the opposite of "covered means accurate", and it matches the known over-pricing of ranked favourites, not a coverage effect.

**Against the Kalshi mid** (11,919 tracked NCAAB legs joined to the game table; every leg joined):

| Tier | All (n, gap ± SE) | Mid ≥ .85 (n, gap ± SE) |
|---|---|---|
| HI | 2,533, +1.7 ± 1.3 | 1,458, −0.7 ± 1.0 |
| MID | 5,271, −0.4 ± 0.8 | 3,065, +0.1 ± 0.7 |
| LO | 4,115, +0.5 ± 0.9 | 2,293, +0.1 ± 0.9 |

By family and side, all bands: LO totals sit at YES +1.7 and NO −0.8, so the fatter LO tails are priced. Among the HI cells:
- **Spread YES: +10.3 pp** (237 legs, 70 games, z 3.55; halves +10.6 / +9.8). This is S572-2.
- **Total NO: +4.7 pp** (534 legs, z 2.09; halves +3.9 / +7.0).
- All other HI cells are within 1.5 pp.

### 4.5 Placed legs (`p5_placed_by_gq.jsonl`)

Unique placed legs, bid ≥ 30c, joined to the tracker GMB tercile by game token.

| Sport | Class | Low GMB (n, hit, mid, gap, z) | Rest (n, hit, mid, gap, z) |
|---|---|---|---|
| NBA | all | 890, 89.3, 87.7, +1.7, 1.60 | 2,143, 86.8, 86.9, −0.1 |
| NBA | PROP_CEILING_NO | 425, 92.7, 88.6, **+4.1, 3.34** | 1,106, 88.9, 87.9, +1.0, 0.87 |
| NBA | PROT_FLOOR_YES | 189, 87.8, 87.3, +0.5, 0.19 | 472, 83.9, 86.3, −2.4, −1.09 |
| NBA | TAIL_TOTAL_NO | 25, 92.0, 86.1, +5.9 | 55, 92.7, 84.5, +8.2 |
| NCAAB | TAIL_TOTAL_NO | 20, 75.0, 85.3, −10.3 | 42, 76.2, 86.3, −10.1 |
| NHL | PROP_CEILING_NO | 158, 81.6, 84.1, −2.5, −0.54 | 442, 87.3, 84.6, +2.7, 1.39 |
| NHL | TAIL_TOTAL_NO | 4, 100, 79.0 | 24, 87.5, 81.3, +6.2 |
| NFL | all | 269 legs, no tracker breadth; −2.8 pp | n/a |

Points for Maya:
- 332 of the 425 low-GMB NBA ceiling NOs are tickers also in the tracked panel, so this is not an independent replication. The other 93 show +1.8 pp.
- By series, rebounds (+7.0, 110 legs) and threes (+5.3, 103 legs) carry the placed effect. In the tracked panel only rebounds do (threes +1.2).
- **The NBA `*PROT` floors that matter most for live tickets show no breadth effect** (+0.5 against −2.4 for the rest, difference z ≈ 0.8).
- The NCAAB tail-total NO deficit (−10 pp) is the same in both breadth groups. This is the known selection effect in our NCAAB picks (CLA-291), not coverage.

### 4.6 What low breadth is, in NBA

| GMB tercile | Games | Players listed per game | Rungs per player | Mean mid | Share before Dec 15 |
|---|---:|---:|---:|---:|---:|
| Low | 32 | 11.4 | 8.63 | 82.8 | 38% |
| Mid | 37 | 12.7 | 9.08 | 82.6 | 43% |
| High | 43 | 14.2 | 8.97 | 82.9 | 44% |

In NBA, low breadth is **fewer players listed**, not shallower ladders. That points to absences or thin rotations as the mechanism behind S572-1. It cannot be tested here, because the tracker extract carries no injury status. The forward test in §9 adds it.

---

## 5. Impact on each leg class we care about

| Leg class | Effect of coverage (this brief) | Action |
|---|---|---|
| **Protected `*PROT` star floors (NBA, NFL)** | None. NBA placed `*PROT` floors +0.5 pp low against −2.4 rest (z ≈ 0.8), so the low-breadth group is not worse. NFL has no breadth panel | No rule. Keep the standing 96c `*PROT` floor (CLA-276/296); it is the cut that rescues tickets (CLA-480: 23 against a null of 5.8) |
| **Right-tail breakouts** | Not measured directly. LO NCAAB totals have fatter tails in the book data, but Kalshi prices them | No rule |
| **Independent extreme tail-total / spread boosters** | NCAAB LO games go 15+ over the total 3.5 pp more often than HI games (book). Kalshi total NO in LO games is −0.8 pp, null. HI total NO is +4.7 pp (S572-2 side lead). NBA and NHL tail-total NO legs beat the mid in both breadth groups, consistent with the existing F550-1 lead | No coverage filter on boosters; it would remove the NHL half of the tail-total NO lead, as CLA-389 found. NCAAB stays off tickets |
| **Dabble 16-leg accuracy** | Dabble legs are not keyed to tracker games. The nearest analog is S572-1 on the under side of NBA rebounds | Annotation only. Log `cov_gq` on Dabble NBA rebound unders for the forward test; no slip changes. Slips stay at exactly 16 legs |
| **Combo multiplier efficiency** | Breadth does not change leg accuracy, so it cannot change keep ratio or credit. Fill pricing is sport-blind (CLA-547) | None |
| **Pre-bet audit** | Useful as a logged field. A ticket built mostly from low-breadth games is a ticket where the rotation may be thin | Log `cla572.cov.v1` (§8) at zero shift, no veto |
| **Post-mortem audit** | Lets the loss autopsy test, every night, whether misses concentrate in low-coverage games | Add `cov_gq` to the miss attribution; alert only under §9 rules |

---

## 6. Exact feature definitions and thresholds

All features are computed at decision time `t0` from rows with timestamp ≤ `t0` for the leg's game.

| Feature | Definition | Domain | Threshold or bucket |
|---|---|---|---|
| `gmb` | Count of distinct Kalshi tickers in the game's event (second ticker token) observed by the tracker at ≤ `t0` | int ≥ 1 | — |
| `cov_gq` | Tercile of `gmb` within (sport, slate date), leg-weighted. Low if `gmb < q(1/3)`, high if `gmb ≥ q(2/3)` | {1, 2, 3} | 1 = LOW |
| `players_listed` | Distinct player tokens in the game's prop markets at ≤ `t0` | int | NBA low ≈ ≤ 11 |
| `pmb` | Distinct stat series for the leg's player in the game | 1–4+ (NBA) | ≤ 3 = narrow menu |
| `att_tier` (NCAAB/NCAAF) | HI if either team is ranked or both are in power conferences; LO if both are low-major; else MID | {HI, MID, LO} | — |
| `harvest_flag` (sport) | CLA-291 as-of flag: UNDER_COVERED (miss share ≥ 5% and ratio < 0.25, hysteresis 0.35 / 4%) or NO_COVERAGE | bool | annotation only |
| `s572_1` | sport = NBA, series = KXNBAREB, side = NO, `cov_gq` = 1 | bool | shadow |
| `s572_2` | sport = NCAAB, (spread YES or total NO), `att_tier` = HI | bool | shadow, research only |

Probability rule: **`p_leg = mid`**. Coverage features apply **zero shift** until §9 is met.

---

## 7. Prototype (not executed; Python was refused in this runner)

Saved as `CLA-572_scripts/cla572_coverage.py`. The jq passes in the README are the executed reference implementation, and their outputs are golden values the Python must reproduce.

```python
"""CLA-572 coverage annotation: research/shadow only. Never changes p_leg."""
import json, math
from collections import defaultdict

def game_token(ticker):    return ticker.split("-")[1]
def player_token(ticker):  p = ticker.split("-"); return p[2] if len(p) > 3 else None

def breadth_table(tracker_rows, t0):
    """tracker_rows: dicts with ticker, ts, sport, date. Only rows with ts <= t0."""
    g = defaultdict(set); pl = defaultdict(set)
    for r in tracker_rows:
        if r["ts"] > t0: continue
        gt = game_token(r["ticker"]); g[gt].add(r["ticker"])
        pt = player_token(r["ticker"])
        if pt: pl[gt].add(pt)
    return {k: len(v) for k, v in g.items()}, {k: len(v) for k, v in pl.items()}

def terciles(legs, gmb):
    """Leg-weighted terciles of gmb within (sport, date). Mirrors jq pass a1."""
    by = defaultdict(list)
    for L in legs: by[(L["sport"], L["date"])].append(L)
    for grp in by.values():
        s = sorted(gmb[game_token(L["ticker"])] for L in grp); n = len(s)
        lo, hi = s[n // 3], s[(2 * n) // 3]
        for L in grp:
            v = gmb[game_token(L["ticker"])]
            L["cov_gq"] = 1 if v < lo else (2 if v < hi else 3)
    return legs

def annotate(leg, att_tier=None, harvest_flag=False):
    s1 = (leg["sport"] == "nba" and leg["ticker"].startswith("KXNBAREB-")
          and leg["side"] == "no" and leg["cov_gq"] == 1)
    s2 = (leg["sport"] == "ncaab" and att_tier == "HI" and
          ((leg["family"] == "spread" and leg["side"] == "yes") or
           (leg["family"] == "total" and leg["side"] == "no")))
    return {"schema": "cla572.cov.v1", "p_leg": leg["mid"], "p_shift": 0.0,
            "rank_shift": 0, "veto": False, "cov_gq": leg["cov_gq"],
            "att_tier": att_tier, "harvest_flag": harvest_flag,
            "s572_1": s1, "s572_2": s2}

def wf_offset(train, key):
    """One logit offset per cell, Newton x5 (mirrors jq pass p4/p6)."""
    cells = defaultdict(list)
    for r in train: cells[key(r)].append(r)
    out = {}
    for k, rows in cells.items():
        b, sy = 0.0, sum(r["y"] for r in rows)
        for _ in range(5):
            p = [1 / (1 + math.exp(-(r["lz"] + b))) for r in rows]
            h = sum(q * (1 - q) for q in p)
            if h > 0: b += (sy - sum(p)) / h
        out[k] = b
    return out
```

Unit-test fixtures (from the executed jq):
- Pass a1 has 26,950 rows; NBA terciles 3,138 / 4,263 / 5,464.
- p4 "All" Brier at the mid = 0.12752.
- p6 NBA rebound NO low cell: n = 457, Brier 0.10144 at the mid and 0.09861 with the offset.

---

## 8. Shadow output schema (`cla572.cov.v1`, one JSON line per candidate leg)

```json
{"schema":"cla572.cov.v1","ts":"2026-12-29T15:10:00-08:00","slate":"2026-12-29",
 "ticker":"KXNBAREB-26DEC29XXXYYY-XXXPLAYER10-8","side":"no","sport":"nba","family":"player_rebounds",
 "mid":0.905,"ask":0.91,"bid":0.90,"p_leg":0.905,"p_shift":0.0,"rank_shift":0,"veto":false,
 "gmb":61,"cov_gq":1,"players_listed":11,"pmb":4,"att_tier":null,
 "harvest_flag":false,"s572_1":true,"s572_2":false,
 "source_asof":{"tracker_last_ts":"2026-12-29T15:05:12-08:00"},
 "outcome":null,"graded_ts":null}
```

Write the lines to `research/claude_architect/reports/CLA-572_scripts/shadow/<slate>.jsonl` (research path only). The post-mortem grades `outcome` after settlement. Nothing reads this file in the live path.

---

## 9. Promotion criteria and multiple-testing ledger

**Ledger.** This brief made 136 looks:

| Pass | Looks |
|---|---:|
| p2 | 27 |
| p3 (contrasts and halves) | 16 |
| p4 (8 rows × 3 arms) | 24 |
| b1 | 12 |
| b2 | 21 |
| p5 | 31 |
| p6 | 5 |

The Bonferroni two-sided 5% bar is |z| ≥ 3.56. **No result clears it**: S572-2 z 3.55, placed NBA ceilings z 3.34, tracked NBA rebounds z 3.19. Add 136 to the shared multiple-testing ledger under the family "coverage / harvest" (CLA-201, 291, 389, 480, 572).

**S572-1 (NBA rebound NO, low GMB): forward test, pre-registered.**
- Data: the first 20 NBA slates after Blaine unseals results from Dec 27 on. Until then, log the shadow field only.
- Pass if all of these hold:
  1. hit − mid ≥ +2.0 pp on ≥ 300 new legs, game-clustered t ≥ 3.0;
  2. the same sign in each third of the window;
  3. the effect survives adding `players_listed` and a count of injured-out players. If the effect goes to zero once player absences are controlled, the mechanism is the absence and the feature is redundant with CLA-182's scratch finding.
- Even on a pass, this is **annotation and ranking only for legs already allowed**. The standing order bars player NO ceiling traps, so S572-1 can never add a ceiling leg to a Kalshi ticket. For Dabble it can only rank NBA rebound unders that already meet the slip rules. Slips stay at exactly 16 legs.

**S572-2 (NCAAB HI spread YES / total NO): research only.** NCAAB stays excluded from live tickets. Forward test on 300+ new legs with t ≥ 3.0; report it to Blaine only if it passes.

**Any coverage-based probability shift** (any sport) needs all of these:
1. Walk-forward Brier gain against the mid on ≥ 5,000 legs with date-clustered t ≥ 3.0.
2. A within-sport effect. Sport-level coverage is sport identity and is closed.
3. No loss of the NHL or NBA tail-total NO legs (the CLA-389 capacity test).
4. A ticket replay that beats the random-drop null (CLA-480 method).
5. Blaine's explicit yes.

**Closed:**
- The sport-level harvest flag, as a probability or veto input, in all six sports.
- GMB tercile offsets pooled by sport.
- NCAAB low-breadth deficit (fails walk-forward).
- Attention-tier offsets at 85c+.

---

## 10. Gaps and next steps (cheapest first)

1. **Tracker export for NFL, NCAAF and MLB series.** This is the only blocker to running §4.1 in all six sports. The work goes in the research extract, not production code.
2. **Injury-count join for S572-1.** `data/predictions/nba_*.json` holds per-player status. Join on game and date and add `out_count` per team.
3. **NCAAF attention table** from `data/raw/cfb/summary/*[0-9].json` (rank and conference). Test the DK close by tier as in §4.4.
4. **Harvester fixes** from CLA-480 §6: pull order by need, a resume cursor, a reserved comment fetch and a health file. These are research-tool changes for the harvester owner once Blaine has seen them. They do not affect leg probability (this brief and three before it).
5. **15% exploration note for Sora:** the "covered means accurate" mirror is what showed up. High-attention NCAAB favourites over-price by 4.5 pp against the book close, and the thin-breadth NBA rebound NO cell beats the mid. If anything is mispriced, it is where attention is high, not where it is low.

---

## 11. Reproducibility

The exact programs are in `CLA-572_scripts/README.md`. Outputs:

| File | Rows |
|---|---:|
| `a1_legs_cov.jsonl` | 26,950 |
| `p2_cal_by_gq.jsonl` | 27 |
| `p3_lo_vs_rest_by_family.jsonl` | 8 |
| `p4_wf_legs.jsonl` | 20,397 |
| `p4_wf_scores.jsonl` | 8 |
| `p6_wf_family_side.jsonl` | 5 |
| `b1_ncaab_attention_book.jsonl` | 3 |
| `b2_ncaab_attention_kalshi.jsonl` | 21 |
| `p5_placed_by_gq.jsonl` | 31 |

Every pass reads saved extracts dated through Dec 26 (NCAAB games through Dec 23).
