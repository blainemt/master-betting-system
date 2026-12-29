# CLA-664 — Live and sharp-market integration × "2. Top actionable discoveries across the harvest"

Claude Architect, Worker 2. Written 2026-12-28, about 06:43–07:15 AM PT. Research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database, restarted no daemons and made no commits. No result from a game on or after December 27, 2026 was read: every outcome comes from `CLA-645_scripts/e645.jsonl`, which ends on December 26. The scope is the six core sports. Harvest rows about soccer, tennis or crypto are listed only to say they are out of scope; their *mechanism* is tested on core-sport legs where that makes sense.

Tools: this runner refuses `python3`, so every number below comes from single-line `jq` programs saved in `CLA-664_scripts/README.md`. The Python prototype `CLA-664_scripts/cla664_harvest_gate.py` mirrors the jq gate stage but **was not executed**.

---

## 0. Bottom line

1. **Section 2 of `research/discovery/reddit_alpha/catalog.md` is a 35-row index, not one hypothesis.** CLA-200 already ran the walk-forward scorecard on it: nothing produced an edge. Asking how the rows combine with live steam, injury news and in-game state leaves **five mechanisms that do something for leg hit rate**. All five are gates, re-quote triggers or audit rules. None is a new probability source:
   - **Row 6, dropping odds.** Steam is a re-quote trigger. The current Kalshi mid already absorbs it.
   - **Row 7, grade only pre-start picks.** This is a phase gate.
   - **Row 16/33, cross-venue fair and devig.** A sportsbook price is a staleness check, not a leg probability.
   - **Row 4, leakage audit.** Every pre-bet field gets an availability timestamp.
   - **Row 34, CLV grading.** A pooled post-mortem grade, with an exact definition.
   Rows 3, 8, 9, 15 and 26–27 are closed against the mid; this brief adds fresh nulls for rows 8 and 15. The MLB rows (1, 2, 18–25) cannot be tested until the season starts.
2. **Fresh result (F10): the placer's screen loses to the current mid.** The screen is ask in [0.90, 0.995] and spread ≤ 8¢. On tracker legs from Dec 3–26 it hits **1.5–2.4 points under its own ask**: NBA 0.922 at 0.937 (n 4,289), NCAAB 0.942 at 0.961, NHL 0.917 at 0.941. Re-checking at the last pre-start quote with a clean book and **mid ≥ 0.90** splits these legs in two:
   - **Dropped legs** (NBA 1,113, NCAAB 902, NHL 206) hit **0.892 / 0.930 / 0.888**, which is exactly their current mid (residual −0.0, −0.8, +0.4 points).
   - **Kept legs** hit at their mid (residual 0.0 / +0.8 / +0.6).
   So the integrated gate's job is simple: **take the leg probability from the clean mid at submit, never from the screen ask, and re-quote at submit.**
3. **Raw ask screens without the spread cap are much worse (F1, F7).** These are the pool paths that filter on ask only. One-sided books (bid < 0.30) are 14% of 90¢+ asks and hit **0.675 (NBA), 0.861 (NCAAB) and 0.675 (NHL)** at asks of 0.96–0.99. Every NHL player-points YES leg quoted at 90¢+ came from such a book: 4 of 13 hit. Wide books (5–8¢) lose 4.6–7.8 points against their ask.
4. **Staleness, as the age of the last quote before the start, does not predict misses once the book is clean** (F2). Pooled residual against the mid is −0.3 to +0.8 points in every age bucket from under 30 minutes to over 6 hours. So the staleness check is "re-quote now", not a time veto. Adding a 120-minute lead rule cut eligible legs by about 20% and changed no calibration (F1, policy GL against G).
5. **Isotonic-style recalibration of the clean mid (row 8) loses walk-forward** in every sport: Brier +1 to +3 ×10⁻⁴ (F4), the same as CLA-660 found for live game lines. **Extreme-favourite bands (row 15)** are calibrated to the mid from 90¢ to 99¢ (F5). The ask carries a 0–2.8 point premium, largest for NBA at 98–99¢: hit 0.956 against an ask of 0.984, n 338.
6. **CLV (row 34) works as a pooled post-mortem grade but not as a per-leg one** (F3). CLV is the last clean pre-start mid minus the screen ask. Its mean tracks the realised residual against the screen ask to within 0.1–0.8¢ per sport, with a day-to-day SD 5–12 times smaller (0.5–0.7¢ against 2.4–8.2¢). The per-leg slope is unstable: NBA 0.75 (SE 0.27), NCAAB 2.1 (0.69), NHL −1.2 (0.71). Use it only for wave- or day-level grading, and always next to realised hits.
7. **Dabble 16-leg proxy (F6).** Take the top 16 legs per date (85–97¢, at most 2 per game, 1 per player-market):
   - Ranked by the clean last mid, slips hit **305 of 320 legs** against 284 of 320 when ranked by the first ask. That is a paired +1.05 hits per slip (SE 0.38, t 2.76, 20 dates). All 16 hit on 8 dates against 5.
   - Without NCAAB the gain is +0.38 hits per slip (t 0.86, 13 dates).
   This is a Kalshi-priced proxy, not real Dabble prices.
8. **Nothing here is ready for promotion.** The gate components are re-statements of findings that already hold with t > 3 (phase, one-sided book, mid floor). They need Blaine's sign-off and a forward count on the sealed window before any production change. §8 gives the criteria and the multiple-testing count (13 versions tested in this brief).

**In dollars:** a 6-leg ticket built from legs the screen prices at 0.94 that really hit 0.885 (the "dropped" group) wins 48.0% of the time instead of the 69.0% priced in. On a $5.00 ticket paid at the fair multiplier of 1.449×, that is an expected loss of about **$1.52 per ticket** before any RFQ markup. With legs that pass the gate, the expected loss falls to roughly the half-spread and markup.

---

## 1. Inputs and what each panel can and cannot show

| Panel | Rows | Span | Fields used | Limits |
|---|---:|---|---|---|
| `CLA-645_scripts/e645.jsonl` (built from `research/forward_tracker/log.jsonl` + `CLA-637` outcomes) | 32,356 tracker legs (NBA 15,312 props; NCAAB 14,615 game lines; NHL 2,429 player points) | Dec 3–26 | first and last pre-tip ask, bid, cal_p, model_p; tip; outcome `y` | Tracker legs, not placed legs. Only **2** `*PROT` tickers, so Protected floors are proxied by standard-mid legs (CLA-303: PROT mid = standard mid). The placer forbids player NO legs and excludes NCAAB, so §3 also reports the placeable subsets. Times share one clock (local −08:00 parsed as Z; see CLA-654 for the ESPN offset) |
| `CLA-644_scripts/j644.jsonl` | placed legs with in-play stamp | Nov–Dec 25 | cited only | — |
| Sibling result tables (CLA-113, 114, 182, 188, 194, 200, 284, 303, 527, 635–660) | — | — | cited with IDs | Not re-run here, except where §3 repeats a check |

Odds API "5M feed": no Odds API parquet or book-timestamp field is readable in this runner, so book steam and news are **taken from sibling briefs, not re-measured**. Per CLA-182 and CLA-651, the Odds API `last_update` is the poll stamp and lines are fresh at fetch. Per CLA-635 and CLA-636, the pool's `sharp_age_min` is the cache file's age (up to 720 minutes for props), not a book timestamp. The spec below therefore asks for a real book timestamp before any sharp-based hold can be PASS-evaluated.

---

## 2. The 35 harvest rows mapped to a live/sharp role

Roles:
- **GATE**: blocks a leg before placement.
- **REQUOTE**: triggers a fresh quote, and the decision uses the new mid.
- **AUDIT**: a pre-bet or post-mortem field.
- **CLOSED**: tested and found null against the mid.
- **SEASON**: MLB, no games until spring.
- **OUT**: not a core sport, or not sports at all.

| # | Row (catalog) | Role | Live/sharp combination and evidence |
|---|---|---|---|
| 1 | MLB BUM/CALL/SELL umpire skill | SEASON / CLOSED | CLA-199 rejected. Umpire assignment is a pre-game field; there is no in-game use until ABS data exists |
| 2 | MLB ABS challenge EV | SEASON | In-game state field for 2027 (challenges left × count leverage). No data on disk; spec only (§6.6) |
| 3 | NBA crew chief O/U ±10 | CLOSED | CLA-200: spread of chief means 3.49 against 3.58 from noise; year-over-year r −0.24. CLA-148…620: 3.6% of misses whistle-caused; steam and close absorb the crew. CLA-527: pre-bet officials closed. **No gate.** The `NBA_FAST_PACE_Z` veto in `tail_total_boosters.py` has no support (CLA-200); it is flagged for Blaine, not edited |
| 4 | NFL XGBoost ensemble, leakage found by a commenter | **AUDIT** | Adopt the checklist as **availability-time stamps on every pre-bet field**. Our own leaks: pool `start_utc` fallback 3 h late (CLA-303, CLA-649); `sharp_age_min` = cache mtime (CLA-635); Odds API `last_update` = poll stamp (CLA-182); tracker vs ESPN clock offset of 28,800 s (CLA-654); ESPN NCAAF "close" contaminated (CLA-062); PFF and paid-feed snapshots leak (CLA-118, CLA-085) |
| 5 | Soccer market-residual framework | OUT | Pattern already in house: the mid is the leg probability (CLA-274) |
| 6 | Soccer "dropping odds predict outcomes" | OUT (mechanism → **REQUOTE**) | On core legs, Kalshi drift is absorbed by the current mid. CLA-645 P1: 451 clean 90¢+ legs that moved ≥2¢ against, residual against the last mid +1.0 points (SE 1.4). CLA-655: walk-forward weight on the Kalshi move = 1.0. CLA-113: book steam passes through one for one. CLA-640: unabsorbed steam ≥4¢ against = −8% EV, so **hold until the Kalshi mid moves** |
| 7 | Soccer live-logged picks; author hid exclusions | OUT (mechanism → **GATE**) | Grade only pre-start picks, which means a phase gate. CLA-641: legs placed after the start −4.1 points against the ask (first 20 minutes −10). CLA-644: in-game NBA 90–96¢ legs hit 0.84 against an ask of 0.925 (z −2.98). CLA-651: recompute `in_play` at submit. The placer uses phase only to count live games (`fast_parlay_placer.py:515-529, 923-929`), not as a gate |
| 8 | Soccer isotonic calibration | OUT (mechanism → CLOSED) | Fresh **F4**: walk-forward binned recalibration of the clean mid is worse in every sport. CLA-660: live game-line isotonic Brier +0.00114 (z 1.17). Keep the rolling calibration **monitor** (CLA-116) only |
| 9 | NBA deterministic props: defensive splits, drop rest, scrub Cup | CLOSED | CLA-200: positional defence pass-through −0.20 (SE 0.22); Cup scrub rejected |
| 10 | Optimise log-loss, date-cut replay | AUDIT | Already our rule: Brier and calibration on chronological folds |
| 11–14 | NN sweep, 15M odds, Polymarket, LLMs: no edge | Prior | Support the market-mid baseline |
| 15 | Kalshi longshot sellers, makers +1.9% | CLOSED | CLA-200: at the bid +1.3 points if always filled, but CLA-194 found filled bids hit 1.8 points less. Fresh **F5**: the mid is calibrated in every 90–99¢ band; the taker pays 0–2.8 points |
| 16 | 13,540 live lines across venues vs FD/DK/Pinnacle fair | **REQUOTE / staleness check** | CLA-284: book prop fair loses to the Kalshi mid. CLA-643: tail-total mid absorbs the DK move. Use the book only to detect a stale Kalshi quote (§5 step 4) |
| 17 | Kalshi BTC options | OUT | Not sports |
| 18–21, 24–25 | MLB pitcher suppression, ELO, next pitch, deception, NineLens, pitch sim | SEASON | Pre-game K/outs floor features; specialist backtests in `research/mlb_specialist/`. Live CSW weight ≤4% (CLA-629) |
| 22–23 | MLB pitcher degradation; bullpen innings | SEASON | The live in-game version is a pull-state hold for K/outs floors (§6.6); untestable until April |
| 26–27 | NBA TRV+, PRISM | CLOSED | CLA-608/609: creation and self-creation are priced; steam × tier null |
| 28 | NCAAB C-ARC | Research-only | NCAAB is excluded from Kalshi tickets |
| 29 | NFL single-game shrinkage | Prior | Late season; nothing to gate |
| 30 | NFL overtime Monte Carlo | Low priority | OT adds a small right tail to totals; booster NO Over legs on NFL are rare. Not tested |
| 31, 35 | NFL/NBA data tooling | — | — |
| 32 | Tennis | OUT | Excluded sport |
| 33 | Pinnacle power devig + Kalshi | **REQUOTE** | CLA-188: power devig calibrates book fair. CLA-281: the tight Kalshi mid beats every devig arm. A devig fair is a staleness detector, **not** a substitute probability when the Kalshi book is one-sided (block instead) |
| 34 | CLV discussions (missing closes) | **AUDIT** | Fresh **F3**: a pooled CLV grade is nearly unbiased with low variance, but the per-leg slope is unstable. CLA-098: the loss-autopsy CLV was biased. Exact definition in §6.5 |

---

## 3. Fresh tests (this brief)

All tests use leak-free pre-start information. The "first" quote is the tracker's first pre-tip log of the leg (the screen). The "last" quote is its last pre-tip log (the stand-in for submit time). A **clean book** means bid ≥ 0.30 and ask − bid ≤ 5¢. The mid is (bid + ask)/2. Standard errors are clustered by game. A residual is `y − p` in points; a positive residual means the probability was too low.

### F10. Emulating the placer screen (ask 0.90–0.995, spread ≤ 8¢ at the screen)

| Sport | Screen legs | Hit | Mean ask | Resid. (SE) | Dropped by gate: n, hit, ask, resid. vs ask, resid. vs last mid | Kept: n, hit, mid, resid. vs mid, resid. vs screen ask |
|---|---:|---:|---:|---:|---|---|
| NBA | 4,289 | 0.922 | 0.937 | −1.5 (0.4) | 1,113; 0.892; 0.919; −2.7; **−0.0** | 3,176; 0.932; 0.932; 0.0; −1.1 |
| NCAAB | 2,356 | 0.942 | 0.961 | −1.8 (0.7) | 902; 0.930; 0.961; −3.1; **−0.8** | 1,454; 0.950; 0.942; +0.8; −1.0 |
| NHL | 676 | 0.917 | 0.941 | −2.4 (1.2) | 206; 0.888; 0.916; −2.8; **+0.4** | 470; 0.930; 0.924; +0.6; −2.2 |

Brier, screen ask against the gate's mid on the kept legs: NBA 0.0717 → 0.0632, NCAAB 0.0533 → 0.0469, NHL 0.0762 → 0.0653.

NBA YES props only, as the proxy for Protected floors (F8/F10): 1,035 screen legs hit 0.909 at an ask of 0.927 (−1.8). The 312 dropped legs hit 0.885 at 0.911 (−2.6, SE 2.0). The 723 kept legs hit 0.920 at a mid of 0.925 (−0.5). NBA YES props with a clean last-quote mid ≥ 0.96 (n 61, any screen) hit 0.984 at a mid of 0.967 (+1.7, SE 1.6). All 13 NHL player-points YES legs asked 90¢+ at the screen had a bid of 0.16 or less (one-sided); 4 hit. This agrees with the standing research rule that `*PROT` YES needs 96¢+ (CLA-276, CLA-296; CLA-648 found 47 of 47 hits).

Width inside the placer's cap: books 6–8¢ wide lose 2.2–2.8 points against the ask, against 1.1–2.5 for 0–5¢ books. That supports tightening `--max-spread` toward 5¢ for parlay legs. This is a research recommendation only.

### F1/F7. The raw ask screen (no spread cap): the path pools and manual lists use

Of the 16,639 legs asked 90–99¢ at the first quote, 34% had clean books, 52% wide books and 14% one-sided books.

| Sport | Book at screen | n | Hit | Ask | Resid. (SE) | Screen mid |
|---|---|---:|---:|---:|---:|---:|
| NBA | clean | 3,817 | 0.922 | 0.936 | −1.4 (0.5) | 0.924 |
| NBA | wide | 1,202 | 0.899 | 0.945 | −4.6 (1.2) | 0.879 |
| NBA | one-sided | 151 | **0.675** | 0.956 | −28.1 (6.4) | 0.545 |
| NCAAB | clean | 1,359 | 0.948 | 0.959 | −1.1 (0.8) | 0.944 |
| NCAAB | wide | 6,951 | 0.897 | 0.969 | −7.3 (0.6) | 0.868 |
| NCAAB | one-sided | 2,108 | **0.861** | 0.989 | −12.8 (1.3) | 0.506 |
| NHL | clean | 444 | 0.905 | 0.931 | −2.5 (1.5) | 0.916 |
| NHL | wide | 567 | 0.887 | 0.965 | −7.8 (1.6) | 0.909 |
| NHL | one-sided | 40 | **0.675** | 0.978 | −30.4 (3.0) | 0.508 |

Clean-at-screen legs, re-checked at the last quote:
- Still ≥ 0.90 at the mid: n 4,545, hit 0.938, residual against the mid 0.0.
- Fell below 0.90: n 1,031, hit 0.880 against a screen ask of 0.909. The residual against the new mid is −0.4.

That is CLA-645's steam-against finding reproduced across all three sports: the re-quote catches it.

Raw-screen policy against gate policy, by half (F1):

| Sport | Half | Raw ask screen: n, hit, p, Brier | Gate G (clean, mid ≥ .90, ask < .985): n, hit, p, Brier |
|---|---|---|---|
| NBA | Dec 3–14 | 2,437; 0.895; 0.940; 0.0959 | 1,462; 0.924; 0.931; 0.0699 |
| NBA | Dec 15–26 | 2,733; 0.922; 0.937; 0.0714 | 2,104; 0.937; 0.930; 0.0588 |
| NCAAB | Dec 3–14 | 6,694; 0.891; 0.976; 0.1037 | 2,807; 0.940; 0.935; 0.0559 |
| NCAAB | Dec 15–23 | 3,724; 0.905; 0.964; 0.0887 | 1,808; 0.938; 0.938; 0.0580 |
| NHL | Dec 3–14 | 740; 0.868; 0.952; 0.1231 | 377; 0.907; 0.920; 0.0848 |
| NHL | Dec 15–26 | 311; 0.932; 0.950; 0.0628 | 167; 0.982; 0.928; 0.0207 |

The gate is calibrated in both halves of every sport. The exception is NHL's second half: +5.4 points on 167 legs and 31 games, which is noise at that size. The gate has no fitted parameters (the floor and caps are fixed in advance), so the halves are a stability check, not a training/test split.

### F2. Staleness: age of the last pre-start quote (clean book, mid 0.85–0.99)

| Age of last quote before start | n | Hit | Mid | Resid. vs mid (SE) | Resid. vs ask |
|---|---:|---:|---:|---:|---:|
| under 30 min | 2,554 | 0.909 | 0.911 | −0.3 (0.7) | −1.4 |
| 30–120 min | 9,576 | 0.915 | 0.912 | +0.3 (0.4) | −0.8 |
| 120–360 min | 2,586 | 0.927 | 0.919 | +0.8 (0.5) | −0.1 |
| over 360 min | 888 | 0.934 | 0.930 | +0.4 (0.9) | −0.6 |

By sport, every cell lies within 2 SE of zero. The worst is NHL over 360 minutes: −1.9 (SE 4.2), n 81. **A clean mid does not go bad just because the tracker last logged it hours earlier.** The losses come from re-pricing (F7) and from in-play placement (CLA-641, CLA-644), not from age as such. The staleness rule is therefore: **fresh GET within 60 s of submit, and decide on that mid.**

### F3. CLV as a grade (row 34): x = last clean mid − screen ask, z = y − screen ask

Legs are clean at both quotes, with a screen ask of 0.85–0.99.

| Sport | n | Mean CLV | Mean realised | Slope z on x (SE) | Daily SD CLV / realised | Daily corr. (dates) |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 6,049 | −1.1 | −1.0 | 0.75 (0.27) | 0.5 / 2.4 | 0.28 (18) |
| NCAAB | 1,222 | −1.4 | −0.8 | 2.10 (0.69) | 0.7 / 8.2 | 0.16 (20) |
| NHL | 787 | −1.7 | −0.9 | −1.20 (0.71) | 0.5 / 4.2 | −0.46 (15) |

CLV buckets:
- NBA: negative CLV (n 1,628) had CLV −3.2, realised −2.6; flat −0.5/−0.5; positive (n 150) +2.7/+0.1.
- NHL: negative CLV (n 342) had CLV −2.8 but realised +0.6.

Reading: as a **pooled** number, CLV tracks realised loss against the screen to within a cent at far lower noise, so it is the right fast grade for a wave or a day. Per leg, and inside NHL, it is not reliable. It must never replace graded hits in a post-mortem.

### F4. Walk-forward recalibration of the clean mid (row 8)

The map uses 2¢ bins of the last mid, offsets shrunk by n + 200, earlier dates only, and test dates from Dec 10.

| Sport | Test legs | Dates | Brier mid | Brier recalibrated | Δ ×10⁻⁴ (SE) |
|---|---:|---:|---:|---:|---:|
| NBA | 5,532 | 12 | 0.08042 | 0.08050 | +1 (1) |
| NCAAB | 4,720 | 13 | 0.06591 | 0.06597 | +1 (<1) |
| NHL | 604 | 8 | 0.06864 | 0.06895 | +3 (1) |

Closed. The clean mid needs no calibration layer, pre-start or live (CLA-660).

### F5. Extreme-favourite bands (row 15), clean last book

| Sport | Ask band | n | Hit | Mid | Resid. vs mid (SE) | Resid. vs ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | 90–92¢ | 1,889 | 0.910 | 0.901 | +0.9 (0.6) | 0.0 |
| NBA | 93–95¢ | 1,512 | 0.929 | 0.930 | −0.1 (0.7) | −1.0 |
| NBA | 96–97¢ | 726 | 0.956 | 0.955 | +0.1 (0.8) | −0.9 |
| NBA | 98–99¢ | 338 | 0.956 | 0.970 | −1.4 (1.1) | **−2.8** |
| NCAAB | 98–99¢ | 1,763 | 0.979 | 0.973 | +0.6 (0.5) | −0.7 |
| NHL | 96–97¢ | 49 | 0.939 | 0.950 | −1.1 (3.5) | −2.6 |

By side: YES legs at 98–99¢ (n 367) hit 0.992 against a mid of 0.973 (+1.8, SE 0.5). NO legs at 98–99¢ (n 1,740) hit 0.972 against a mid of 0.972.

The top band adds at most 1.5% to the multiplier, while the NBA 98–99¢ ask over-states the hit rate by 2.8 points. That supports the existing 98¢ cap on combo legs as a **multiplier-efficiency** rule rather than an accuracy rule. In the shadow replay, legs failing only that cap hit 0.98 (F9).

### F6. Dabble 16-leg proxy

Per date: legs at 85–97¢, ranked by price, at most 2 per game and 1 per player-market, top 16. Only dates where both arms fill 16 are counted.

| Universe | Dates | First-ask rank: hits / 320, expected, all 16 hit (expected) | Last clean mid rank: hits, expected, all 16 hit (expected) | ≤14 hits (A / G) | Paired Δ hits per slip (SE, t) |
|---|---:|---|---|---|---|
| NBA + NHL + NCAAB | 20 | 284; 307.0; 5 (10.3) | **305**; 308.1; **8** (10.95) | 11 / 3 | +1.05 (0.38, 2.76) |
| NBA + NHL only | 13 | 190 / 208; 199.1; 4 (6.45) | 195 / 208; 199.2; 4 (6.54) | 5 / 3 | +0.38 (0.45, 0.86) |

The gate arm is close to its expected count (305 against 308). The ask arm misses by 23 legs, which is the one-sided and wide NCAAB books. CLA-645 P6 and CLA-657 P6 found the same direction on a different band. Dabble prices are not on disk after Nov 14 (`data/dabble_board`), so this measures **leg selection accuracy only**.

### F9. Shadow replay of the gate stage (`shadow_gate664_dec03_26.jsonl`, 32,356 rows)

| Action | NBA n / hit / p_leg | NCAAB | NHL |
|---|---|---|---|
| PASS | 3,566 / 0.932 / 0.931 | 4,615 / 0.939 / 0.936 | 544 / 0.930 / 0.923 |
| BLOCK_BOOK | 672 / 0.708 / 0.711 (ask 0.83) | 1,382 / 0.849 / 0.827 (ask 0.894) | 54 / 0.648 / 0.648 (ask 0.905) |
| FAIL_CAP98 | 109 / 0.982 | 972 / 0.980 | 3 / 1.000 |
| FAIL_FLOOR | 10,965 / 0.795 / 0.791 | 7,646 / 0.767 / 0.761 | 1,828 / 0.800 / 0.790 |

Among legs the raw ask screen passed:
- PASS: 8,611 legs, hit 0.936 against a screen ask of 0.961.
- FAIL_FLOOR: 5,556 legs, hit 0.839 against a screen ask of 0.950, which matches their new p_leg of 0.837.
- BLOCK_BOOK: 1,388 legs, hit 0.859 against a screen ask of 0.972.

42% of PASS legs had moved ≥2¢ since the screen, so a re-quote at submit is routine, not exceptional.

---

## 4. How the surviving rows combine with steam, news and in-game state

**Timing ladder (Pacific time):**

| When | Source | Action | Evidence |
|---|---|---|---|
| Early screen (morning, or T−6 h or more) | Kalshi GET; prewarm pool | Build the candidate list on the **clean mid**, not the ask. Store `mid_screen` and `book_screen` | F7, F10 |
| Injury window (NBA about T−90 to T−30; NHL goalies about 2:30 PM PT) | ESPN / league injury feed; Odds API 5-minute poll | A news hit on the player or team means HOLD until Kalshi re-quotes (at least one fresh GET after the news). An injury status of `None` is **NOT_EVALUATED**, not clear | CLA-114 (Kalshi lags ESPN by 10–20 min); CLA-650 (prewarm injury gate fails open on `None`); CLA-653 (fresh news costs nothing once re-quoted) |
| Each Odds API poll (5 min) | Book line + power devig fair | If the book moved since the last Kalshi quote and \|book fair − Kalshi mid\| ≥ 4¢ against the leg: HOLD and re-quote. Never use the book fair as p_leg | CLA-113, CLA-188, CLA-284, CLA-640, CLA-643 |
| Submit (T−0 to 60 s) | Fresh Kalshi GET | Recompute phase from an authoritative start time. If in play: BLOCK. Then book quality, then mid floor, then the 98¢ cap | F2, F9, F10; CLA-641, 644, 649, 651 |
| Fill | RFQ / combo | Log the fill ask and the in-play share. In-play legs raise the log markup by +0.30 (SE 0.13, 21 test fills) | CLA-645 P5 |
| Post-mortem (after settlement) | Graded legs + last clean pre-start mid | Pooled CLV and realised residual by wave, side by side | F3; CLA-098 |

**Combination rule:** the harvest adds no multiplicative "boost" to any leg. Steam and news change the *time* at which the mid is trusted, never the probability itself. Live in-game state is a BLOCK for parlay legs until a separate live-probability lane is validated. CLA-644 found in-game 90–96¢ legs hit 0.84 whatever the ask; CLA-617 and CLA-651 found a pregame-mid Poisson live re-price calibrated for NHL. That is a future lane, not this gate.

---

## 5. Gate G664: exact specification

### 5.1 Feature definitions (computed per leg at submit time `t_submit`)

| Field | Definition |
|---|---|
| `bid_submit`, `ask_submit` | Side-adjusted best bid and ask from a Kalshi GET no older than 60 s |
| `book_submit` | `ONE_SIDED` if bid < 0.30; else `WIDE` if ask − bid > 0.05; else `CLEAN` |
| `mid_submit` | (bid + ask)/2 |
| `p_leg` | `mid_submit` (NCAAB research only: min(cal_p, ask), per CLA-181/208) |
| `mid_screen`, `drift` | Mid at the first screen; drift = mid_submit − mid_screen |
| `steam` | `AGAINST` if drift ≤ −0.02, `WITH` if drift ≥ +0.02, else `FLAT` |
| `phase_at_submit` | `IN_PLAY` if t_submit ≥ authoritative start (ESPN or league schedule, **not** the pool `start_utc` fallback, which runs 3 h late), else `PREGAME` |
| `news_state` | `FRESH_NEWS` if an injury or lineup item for the player or team has a timestamp after the last Kalshi quote; `CLEAR` if a status was fetched in the last 30 min and nothing new appeared; `NOT_EVALUATED` otherwise |
| `sharp_state` | `STALE_KALSHI` if the Odds API book `last_update` (book stamp, not file mtime) is later than the Kalshi quote time and \|power-devig fair − mid_submit\| ≥ 0.04 against the leg; `OK` if checked; `NOT_EVALUATED` if no book stamp exists |
| `cls` | `prot_yes` (`*PROT` YES player floor), `booster_no` (team spread or total NO), `ml_yes`, other |

### 5.2 Decision order

```
if phase_at_submit == IN_PLAY:                 BLOCK_PHASE
elif book_submit != CLEAN:                     BLOCK_BOOK
elif news_state == FRESH_NEWS:                 HOLD_REQUOTE   (re-GET; re-run gate)
elif sharp_state == STALE_KALSHI:              HOLD_REQUOTE   (at most 2 polls, then FAIL_STALE)
elif cls == prot_yes and p_leg < max(floor, 0.96):  FAIL_FLOOR
elif p_leg < floor:                            FAIL_FLOOR      (floor = Blaine's requested probability floor)
elif ask_submit >= 0.985:                      FAIL_CAP98      (multiplier efficiency)
else:                                          PASS
```

- `NOT_EVALUATED` never counts as PASS evidence. It is written to the audit row. It blocks only where a standing order requires the check: an injury check before a pregame ticket.
- Ticket rules applied after the per-leg gate (unchanged standing orders): Protected Picks on; every YES player prop is `*PROT`; no player NO ceilings; no NCAAB on live tickets; distinct players; at most 2 same-team NHL NO-points legs (CLA-642). If the safer rung of a player is at its exposure cap, **switch player; never drop to a tighter rung** (CLA-306).
- Dabble: rank PASS legs (85–97¢ band) by `p_leg`, at most 2 per game, 1 per player-market, exactly 16 legs. On NHL slates, re-run after the 2:30 PM PT goalie window.

### 5.3 Prototype

`CLA-664_scripts/cla664_harvest_gate.py` holds pure functions (`book_quality`, `phase_at`, `gate_leg`, `shadow_row`, `sixteen`) and a CLI that turns a JSONL of leg snapshots into shadow rows. **It was not executed** (python refused). The executed reference is the jq stage in the README (step S1), which produced the 32,356-row shadow file. The Python mirrors it field for field, except for the news, sharp and phase inputs, which the tracker panel does not carry and the jq stage writes as constants.

---

## 6. Impact by target

### 6.1 Protected star floors (`*PROT` YES)
- Floor on `mid_submit` ≥ 0.96 for `*PROT` YES. NBA YES at mid ≥ 0.96: 61 legs, hit 0.984. CLA-648: 47 of 47 at any timing.
- NBA YES props dropped by the gate hit 0.885 against a screen ask of 0.911. The gate keeps such legs off Protected tickets, where a miss costs the whole parlay: the protection refunds only one leg.
- Injury news is the main live risk to a star floor. HOLD until the re-quote; never place on `news_state = NOT_EVALUATED`.

### 6.2 Right-tail breakouts
Nothing in the harvest prices breakouts better than the mid. Rows 9 and 26–27 are closed. Live: breakout YES rungs are not parlay legs under the gate (they fail the 0.90 floor). No change.

### 6.3 Independent extreme tail-total/spread boosters (team NO)
- Apply the same gate. NCAAB wide or one-sided game-line books lose 7.3–12.8 points against the ask (F7). NCAAB is research-only for tickets anyway, but the same book-quality trap applies to NBA, NHL and NFL booster NO legs.
- The DK/Odds API move is absorbed by the tail-total mid (CLA-643). A booster NO with unabsorbed book steam ≥4¢ against it is HOLD_REQUOTE.
- No crew or referee veto (rows 3, NHL crew): closed (CLA-200, CLA-618, CLA-527).

### 6.4 Dabble 16-leg accuracy
Rank by the clean last mid: +1.05 hits per slip (t 2.76) with NCAAB in the pool; +0.38 (t 0.86) on NBA + NHL. All-16 dates rose from 5 to 8 of 20. A forward test is needed (§8).

### 6.5 Combo multiplier efficiency
- In-play legs add RFQ markup (+0.30 log; CLA-645 P5), so BLOCK_PHASE also protects the multiplier.
- 98.5¢+ legs add under 1.5% to the multiplier, and their ask over-states the hit rate by up to 2.8 points (NBA). Keep the cap.
- Pricing a ticket on one-sided or wide asks inflates the *believed* win probability. The 6-leg example in §0 costs about $1.52 per $5.00 ticket.

### 6.6 Pre-bet and post-mortem auditing
- **Pre-bet snapshot (immutable):** write the §7 shadow row for every leg *considered*, not just placed, with every timestamp (`t_screen`, `t_submit`, `book_stamp`, `news_stamp`, `start_source`). This is row 4's checklist made concrete.
- **Post-mortem CLV:** `clv_leg = last clean pre-start mid − fill ask`. Report it pooled per wave and per day **next to** the realised `mean(y − fill ask)`. Do not grade single legs on CLV (F3 slopes 0.75 / 2.1 / −1.2). Exclude cash-outs from wins (see the legs_all ledger trap).
- **MLB (season):** spec the in-game pull-state hold now (pitch count ≥ 85 or a bullpen warm-up flag → HOLD on K/outs floors) and the ABS challenges-left field. Test in April on a fresh season split.

---

## 7. Shadow-output schema: `cla664.harvest_gate_leg.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla664.harvest_gate_leg.v1` |
| `leg` | str | `TICKER:side` |
| `sport`, `market`, `cls`, `game`, `date` | str | `cls` ∈ prop_yes, prop_no, game_yes, game_no (prot_yes / booster_no in live use) |
| `t_screen`, `t_submit` | int epoch s | One clock; record the source offset |
| `lead_min_submit` | int | (start − t_submit)/60 |
| `phase_at_submit` | str | PREGAME / IN_PLAY; `start_source` recorded live |
| `ask_screen`, `bid_screen`, `book_screen` | num, num, str | |
| `ask_submit`, `bid_submit`, `book_submit` | num, num, str | CLEAN / WIDE / ONE_SIDED |
| `mid_screen`, `mid_submit`, `drift`, `steam`, `requote` | num, num, num, str, bool | requote = \|drift\| ≥ 0.02 |
| `news_state`, `sharp_state` | str | CLEAR / FRESH_NEWS / NOT_EVALUATED; OK / STALE_KALSHI / NOT_EVALUATED |
| `p_leg`, `floor` | num | p_leg = mid_submit |
| `kalshi_eligible` | bool | false for NCAAB |
| `ask_screen_pass` | bool | Would the raw ask screen have passed it |
| `action` | str | PASS / BLOCK_PHASE / BLOCK_BOOK / HOLD_REQUOTE / FAIL_FLOOR / FAIL_CAP98 / FAIL_STALE |
| `y` | int or null | Filled only at grading; null for unsettled rows |

The Dec 3–26 replay sets `phase_at_submit = PREGAME`, `news_state = sharp_state = NOT_EVALUATED` (the panel has no such inputs), so it cannot emit BLOCK_PHASE or HOLD_REQUOTE.

---

## 8. Promotion criteria (nothing here is promoted; Blaine decides)

| Component | Forward test | Pass bar |
|---|---|---|
| G-B: clean book + mid floor at submit (replaces the ask-only floor) | Placeable legs (`*PROT` YES, booster NO, moneyline YES; NBA, NHL, NFL) on sealed-window slates, once Blaine opens them | ≥ 600 legs and ≥ 10 slates. Paired test "screen-pass but gate-fail" legs against their screen ask: residual ≤ −2 points with **t ≥ 3.0**. Gate-pass legs calibrated: \|hit − mean p_leg\| < 1.5 points. Brier(p_leg) < Brier(ask) |
| G-P: phase BLOCK at submit | Every placed or considered leg with authoritative start times | Zero in-play legs on pregame tickets; no test needed beyond CLA-641/644 (already t > 3) |
| G-N/S: news and sharp HOLD | Needs a book `last_update` stamp and a news timestamp in the pool (not present now) | ≥ 200 HOLD events; legs re-quoted after HOLD calibrated to the new mid; HOLD → FAIL share reported |
| Dabble ranking by clean mid | ≥ 20 forward NBA + NHL slates, real Dabble legs | Paired hits per slip t ≥ 3.0 against current selection |
| CLV pooled grade | Post-mortems for 2 weeks | Wave-level CLV and realised residual reported together; no leg-level use |

- **Multiple-testing ledger:** this brief tested **13 versions**: F1 A/G/GL, F2, F3, F4, F5, F6 two universes, F7, F8 G and G96, F9, F10. Log them under CLA-664.
- **Holdout:** keep one untouched holdout (every third forward slate date) out of every tuning step.
- Backtest 05 stays first. Dec 27+ results stay sealed until Blaine says otherwise.

---

## 9. Red team (Maya) and limits

1. **Tracker legs are not placed legs.** The tracker carries NBA player NO legs and NCAAB lines, which the placer forbids or excludes, and almost no `*PROT` tickers (2). The placeable-proxy rows (F8, F10 NBA YES) are smaller: SE 1.0–2.0 points.
2. **The "last pre-tip quote" stands in for submit time.** Real submits happen earlier, so live drift between submit and start is not captured. CLA-645 shows that drift is absorbed by the mid, so the gate's p_leg remains the right input, but the measured hit rates are at the tracker's last log.
3. **The F1/F7 raw-screen loss mostly disappears once the placer's 8¢ spread cap applies (F10).** The headline that survives is the 1.5–2.4 point shortfall of the placer screen and its full explanation by the current mid. Quoting the raw-screen −8.5 points as the placer's loss would be wrong.
4. **NHL second half +5.4 points (n 167)** and **NHL CLV slope −1.2**: both rest on few games. Neither is used for any rule.
5. **The Dabble proxy uses Kalshi prices** and a 2-per-game cap. Real Dabble boards and pricing differ. The NCAAB-inclusive gain comes from bad NCAAB books.
6. **News and sharp components are not tested here.** Their thresholds (4¢ book gap, 20-minute news lag, 2 polls) come from CLA-114, CLA-640, CLA-643 and CLA-653, and need the book and news timestamps that the pool lacks (CLA-635, CLA-649, CLA-650).
7. **No Dec 27+ outcome was used.** The shadow file includes no unsettled rows.

---

## 10. Exploration note (Sora, 15% slot)

- Hypothesis for Maya: the **width at the first screen** (6–8¢ inside the cap) predicts a 1–1.5 point extra miss against the ask, but not against the later mid (F10). If true, the cheapest fix is to re-quote wide legs only. Testable on the forward window.
- Dead end: an age-of-quote veto (F2 flat).
- Dead end: binned or isotonic recalibration of the clean mid (F4, CLA-660).

---

## 11. Reproduction

All programs are single-line jq, saved in `CLA-664_scripts/README.md` with their check values. The input is only `CLA-645_scripts/e645.jsonl`. The output files are `f1_gate_replay.json`, `f2_staleness.json`, `f3_clv_grade.json`, `f4_binned_recal_wf.json`, `f5_tail_bands.json`, `f6_sixteen_A_vs_G.json`, `f7_ask_screen_attribution.json`, `f8_yes_props_gate.json`, `f9_shadow_actions.json`, `f10_placer_emulation.json` and `shadow_gate664_dec03_26.jsonl`. The production reference read was `research/live_snipe/fast_parlay_placer.py` (1,116 lines at 06:50 PT): `standing_rule_problems` at lines 342–382 (price on ask, `--max-spread` default 0.08 at line 1065, phase only counted at lines 515–529 and 923–929).
