# CLA-887: Live and sharp-market integration of the CLA-745/795 in-play findings (pass 3)

Claude Architect, Worker 2 (The Architect/Professor; Devon builds, Maya audits). Dec 30, 2026, about 2:37–3:30 AM PT. Research, spec and prototype only.

**What I did and did not touch**
- I placed no bets, sent no RFQs, and touched no production code or daemon. Nothing was committed.
- I opened no SQLite database, `-wal`/`-shm` file or parquet.
- Outcomes come only from slates up to Dec 26. The shadow file has 0 rows dated after Dec 26, and `research/live_game/forward/dec27_2026-12-27/` was not read. The holdout stays sealed.
- Scope is the six core sports. The data in this pass is NBA (in-game Kalshi game lines plus placed legs). NCAAB is excluded.

**Tools.** `python3` needed approval in this runner, so every number comes from inline `jq`. The Python port in `CLA-887_scripts/` is unexecuted.

## Executive summary

CLA-795 showed the early-window loss was a game shock, not a minute effect. CLA-837 showed score state does not forecast it. This pass asks the remaining question in the brief: **do live sharp-book steam, injury news, in-play price moves or quote staleness forecast it, and should any of them gate or boost a leg before placement?** I joined the same 108-game NBA in-game grid (13,408 first-observation contracts at 85–99c, Dec 11–26) to DraftKings open and close lines, the rebuilt ESPN injury event log, the contract's own 5-minute price path, and the as-of score.

1. **No pre-tip input forecasts the shock games.**
   - 24 of 108 games (22%) ran −10 pp or worse against the ask in the first 20 minutes. The game-level SD of that residual is 11.2 pp.
   - Games whose line moved (spread 2+ points or total 4+ points): 12 shock games of 54. Quiet-line games: 12 of 54.
   - Games with a late Out (20+ projected minutes, first seen inside 6 hours of tip): 8 of 44. No late Out: 16 of 64.
   - The nine E9 games split 4 moved to 5 quiet, and 6 late-Out to 3 none.
2. **Injury news is priced. REJECT it as an accuracy gate; keep it as a hold-and-requote trigger.** Contracts in late-Out games ran **+0.93 pp vs the ask (SE 1.59, 44 games)** in the first 20 minutes, against −1.39 (SE 1.46) with no news. Oriented by which team lost minutes, both sides are null (+0.19 and −0.56).
3. **In-play price moves carry no signal. REJECT chase and dip rules.** Across five 5-minute move buckets the residual sits between +0.13 and +0.75 pp. Contracts that had risen 5c or more since tip ran +1.17 pp (SE 2.72, 89 games) in the first 20 minutes and −0.74 (SE 1.55, 108 games) at 20–60 minutes. CLA-795's placed-leg "chase" lean (−8.6 pp on 14 legs) does not replicate.
4. **Quote-versus-score staleness is rare and not a proven loss source.** After a 5+ point swing against a spread contract, the quote repriced within one grid step 95.9% of the time (2,175 of 2,267 rows) and was then calibrated (+0.21 pp). The 92 quotes that did not move ran −2.12 pp (SE 3.15, 38 games). **Use it as a requote trigger, not a block.**
5. **Pregame sharp steam: the veto is REJECTED; the with-steam side is a shadow lead.**
   - Kalshi mids at tip already equal the DraftKings close. The steam-signed gap between a close-based score model and the mid is +0.17 pp; against an open-based model it is −2.40 pp. Makers have absorbed the move.
   - Even so, contracts on the side the line moved toward out-hit contracts on the other side by **+2.11 pp in the first 20 minutes (SE 1.42, t 1.49, 91 games)** and +2.25 at tip (t 1.62). All windows: +1.11 (t 1.01).
   - Walk-forward (test dates Dec 13–26): blocking against-steam contracts in the first 60 minutes removes contracts that ran only **−0.91 pp (SE 2.04, n 2,123)**. A learned steam offset on the mid improves Brier by 0.000088 (t −0.78).
   - With-steam contracts at 90c+ in the first 60 minutes are the one lead, logged as S887-1. On the 12 walk-forward test dates they hit 0.971 against an ask of 0.946: +2.54 pp (SE 1.04, t 2.44, n 1,678, 84 games). **On all 14 dates the same cell is +1.62 pp (SE 1.28, t 1.26, n 1,794, 91 games)**, because the test window leaves out Dec 11–12, its two worst dates. The all-dates figure is the one to carry forward.
6. **Placed legs agree.** The placed early-window loss is the same size in news games (−7.14 pp, 6 games) and no-news games (−8.75, 3 games), and it appears on the with-steam side too (−8.43, 5 games).
7. **Executed shadow stage `cla887.live_sharp_inplay.v1`.** On 13,408 contracts, `PASS` rows hit 0.914 against an ask of 0.912 (+0.27 pp, SE 0.71, Brier 0.0767). `BLOCK_WIDTH` rows (width over 5c) hit 0.792 against 0.899 (−10.68 pp, SE 3.67, 202 contracts, 61 games). The width block is the only live check that moves accuracy, and it is CLA-781's, on the same games CLA-795 and CLA-837 used.

**Verdicts.** No new gate. Steam, news and score staleness enter the pre-bet path as **freshness and hold checks plus shadow flags**, not as probability changes. F1 (fail-closed start) stays. F2 (minute veto) stays withdrawn. Nothing reaches forward t ≥ 3.0, and Holm across this family needs about 3.9. **No promotion.** Paper first, and nothing goes live without Blaine's yes.

---

## 1. What this pass adds

| Open item | Earlier passes | CLA-887 |
|---|---|---|
| "The E9 loss is a game shock visible only after the fact" | CLA-795 (timing), CLA-837 (score state) | Tested against every pre-tip live/sharp input on disk: book steam, injury news (§2, §3, §6) |
| "Buying a leg whose price has already risen in play leans negative" (CLA-795 §3.4, 9 games) | Placed legs only | Market-wide momentum and since-tip move test on 108 games (§4) |
| "The stale-quote mechanism is a hypothesis" | CLA-795 tested minutes only | Direct test: quote that did not move after a score swing (§5) |
| Live gate for explicit in-play requests | Width block; V837 gap flag (shadow) | Timing and staleness spec with an executed shadow stage (§8) |

**Data, all read-only**

| Source | Rows | Use |
|---|---|---|
| `CLA-837_scripts/gj.jsonl` | 92,701 | CLA-795 grid joined to the as-of score. 65,122 rows at 85–99c in 108 games feed `f887.jsonl` |
| `data/raw/nba_v2/summary/4019*.json`, `data/raw/grading/espn_nba_4019*.json` | 643 files up to Dec 26 | DraftKings `pickcenter` open and close, spread and total. Header and odds fields only. 108 of 111 grid games have both |
| `CLA-689_scripts/ev689c.jsonl` | 325 events | Rebuilt ESPN injury log. 192 Out events join 86 grid games. `tseen` is when our snapshots first held the note; `fpm` is the player's projected minutes |
| `CLA-837_scripts/pl.jsonl` | 465 placed NBA in-play legs | 302 carry a team or total orientation |
| `CLA-837_scripts/mpred2.json` | 20,103 | Score-state model, for the overlap check in §2.4 |

**Conventions**
- Residual = hit − ask in pp. SE is clustered by game.
- Windows are wall-clock minutes from the grid tip: 0–20, 20–60, 60+. The grid tip is 10–15 minutes after ESPN's listed start in 103 of 108 games.
- Universe: first observation per ticker, side and window with the ask in [0.85, 0.99). This is CLA-795's rule.
- E9 = the nine games holding placed 0–20 minute legs.

**Feature definitions**

| Feature | Definition |
|---|---|
| `dsp`, `dtot` | DraftKings close minus open: home spread (negative = home favoured) and total |
| `steam_pts` | Spread contract on team T: (−`dsp`) × (+1 if T is home, else −1) × (+1 YES, −1 NO). Total contract: `dtot` × (+1 YES, −1 NO) |
| `steam_align` | `WI` if `steam_pts` ≥ 1.0 (spread) or ≥ 2.0 (total); `AG` if ≤ −1.0 or ≤ −2.0; else `FL`. "Strong" doubles both thresholds |
| `news_flag` (F6) | Σ `fpm` ≥ 20 over Out events with `tseen` in [tip − 6 h, tip) |
| `mom5` | mid now − mid at the previous grid point (5 minutes earlier), where that point exists |
| `tip_move` | mid now − mid at the grid tip |
| `stale_vs_score` | Spread contract: cushion fell 5+ points over the last 5 minutes and the mid fell by less than 1c |
| `w_quote` | YES ask + NO ask − 1 |

Thresholds were fixed before the first table: 1 point and 2 points follow CLA-869 and CLA-872; 5c and 4c moves follow CLA-795 §3.4 and CLA-718.

---

## 2. Pregame sharp steam × in-play window

Line moves in the 108 games: the spread moved 1+ point in 77 and 2+ points in 37; the total moved 2+ points in 69 and 4+ points in 27. In all, 91 games have at least one moved market.

### 2.1 Cells (hit − ask, SE; contracts, games)

| Window | Against steam | Flat line | With steam |
|---|---|---|---|
| **0–20 min** | −1.42 (2.20); 1,015, 91 g | −4.01 (2.31); 1,133, 53 g | **+2.43 (1.50); 1,348, 91 g** |
| 20–60 min | −0.26 (1.92); 1,285 | −2.21 (1.87); 1,341 | +2.25 (1.44); 1,512 |
| 60+ min | +0.20 (1.24); 1,840 | +0.94 (1.23); 1,886 | +0.86 (1.36); 2,048 |
| Quote standing at tip | −1.94 (2.19); 798 | −3.41 (2.40); 907 | +2.31 (1.55); 1,085 |
| 0–20 min, strong move | −2.26 (3.51); 428, 53 g | | +2.86 (2.08); 608, 54 g |
| 20–60 min, strong move | −1.30 (3.02); 546 | | +4.76 (1.64); 643 |
| 0–20 min, outside E9 | −1.60 (2.28) | −2.54 (2.22) | +2.81 (1.51) |

A single cell's residual mixes the steam effect with that window's level. The contrast in §2.2 removes the level.

### 2.2 Game-clustered contrast: mean of s × (hit − mid), s = +1 with steam, −1 against

| Cut | Contracts (games) | Contrast, pp (SE) | t |
|---|---|---|---|
| All windows | 9,048 (91) | +1.11 (1.10) | 1.01 |
| **0–20 min** | 2,363 (91) | **+2.11 (1.42)** | 1.49 |
| 20–60 min | 2,797 (91) | +1.39 (1.31) | 1.07 |
| 60+ min | 3,888 (91) | +0.30 (1.07) | 0.29 |
| First 60 min | 5,160 (91) | +1.72 (1.29) | 1.33 |
| First 60 min, outside E9 | 4,763 (84) | +1.87 (1.31) | 1.43 |
| Quote standing at tip | 1,883 (91) | +2.25 (1.39) | 1.62 |
| Strong moves, all windows | 3,911 (54) | +2.66 (1.51) | 1.75 |
| 90c+ asks, 0–20 min | 1,462 (91) | +1.92 (1.21) | 1.58 |
| Spreads / totals | 4,930 / 4,118 | +1.22 (1.54) / +0.98 (1.61) | 0.79 / 0.61 |
| Spread NO (tail-spread booster form) | 4,173 (77) | +1.12 (1.54) | 0.73 |
| Total NO Over (tail-total booster form) | 2,150 (69) | +0.66 (2.13) | 0.31 |
| Dec 11–18 / Dec 19–26 | 4,700 / 4,348 | +1.71 (1.62) / +0.46 (1.48) | 1.06 / 0.31 |

- By date, 9 of 14 dates are positive.
- Four games show implausible `pickcenter` moves, three of them on Dec 25: GSW@IND Dec 16 (spread −1.5 to −7.5, total 233.5 to 225.5), OKC@MIN (spread 3.5 to −3.5, total down 8), PHI@LAL (total down 16) and SAS@NYK (spread −1.5 to 4.5, total down 18). These look like a live line stored as the close. Dropping them gives +2.01 (SE 1.30) for the first 60 minutes.
- The sign matches the prop leads S869-1 (CLA-869) and S872-1 (CLA-872). The size is 1–3 pp and no cut reaches t 2.

### 2.3 Chronological walk-forward (expanding by date; test dates Dec 13–26; 12,338 contracts, 99 games)

Steam offset arm: p = mid + s × h for contracts in the first 60 minutes. h is the mean of s × (hit − mid) on earlier dates, with at least 200 training contracts, clipped to [0, 0.05]. The learned h ran 0 (Dec 13–16), then 0.5 to 2.0 pp.

| Arm | Brier | Δ vs mid (SE, t) | Δ vs ask (SE, t) |
|---|---|---|---|
| Ask | 0.07604 | | — |
| Mid | 0.07574 | — | −0.000306 (0.000258, −1.18) |
| Mid + steam offset | 0.07565 | **−0.000088 (0.000112, −0.78)** | −0.000394 (0.000280, −1.41) |
| First 60 min only (7,022): mid + steam offset | 0.07799 vs 0.07815 | −0.000155 (0.000197, −0.78) | |

Veto and boost arms, first 60 minutes, forward:

| Set | Contracts (games) | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|
| **Blocked: against steam** | 2,123 (84) | 0.897 | 0.906 | **−0.91 (2.04)** |
| Kept | 4,899 (99) | 0.920 | 0.914 | +0.56 (1.26) |
| With steam | 2,668 (84) | 0.948 | 0.917 | +3.10 (1.24), t 2.50 |
| Against steam, 90c+ | 1,156 (84) | 0.926 | 0.939 | −1.34 (1.81) |
| **With steam, 90c+ (S887-1)** | 1,678 (84) | **0.971** | 0.946 | **+2.54 (1.04), t 2.44** |

**The same S887-1 cell on all 14 dates** (ask 0.90–0.99, first 60 minutes, width ≤ 5c; `a10_s887_prereg_cell.json`):

| Set | Contracts (games) | Hit | Ask | Hit − ask (SE) | t |
|---|---|---|---|---|---|
| **With steam** | 1,794 (91) | 0.962 | 0.946 | **+1.62 (1.28)** | 1.26 |
| Against steam | 1,244 (91) | 0.928 | 0.939 | −1.08 (1.69) | −0.64 |
| Flat line | 1,430 (53) | 0.912 | 0.942 | −2.99 (2.13) | −1.41 |
| With minus against, vs mid | 3,038 (91) | | | +1.52 (1.09) | 1.40 |
| With steam, four suspect games dropped | 1,670 (87) | 0.966 | 0.945 | +2.04 (1.22) | 1.67 |
| With steam, Dec 11–18 / Dec 19–26 | 906 / 888 | 0.964 / 0.961 | 0.946 / 0.946 | +1.80 (1.81) / +1.43 (1.82) | 0.99 / 0.78 |

- 10 of 14 dates are positive. Leaving out one game at a time moves the cell between +1.55 and +2.25.
- The walk-forward table starts at the third date. Dec 11 (one game, 10 contracts, −94 pp) and Dec 12 (109 contracts, −5.5 pp) fall outside it, which is why its t is 2.44 and the all-dates t is 1.26. Maya's reading: the smaller number is the fair one.

**Verdict.** The veto blocks 30% of early contracts for under 1 pp, inside half an SE: rejected. The offset does not beat the mid. The with-steam boost is a weak lead (t 1.3 on all dates), well below the bar.

### 2.4 Is this the CLA-837 model gap again? (Maya)

CLA-837's score-state model uses the DraftKings close as drift, so a steam effect could just be its boost flag. On the `mpred2` universe (13,712 moved-line contracts, 84 games, Dec 13–26):

| Quantity | Value |
|---|---|
| Steam-signed gap, close-based model minus mid | +0.12 pp (at tip +0.17) |
| Steam-signed gap, open-based model minus mid | −1.76 pp (at tip −2.40) |
| Contrast, 0–20 min | +2.85 (SE 1.44), t 1.98 |
| Contrast at tip | +2.89 (SE 1.32), t 2.19 |
| Contrast, 0–20 min, within \|model gap\| < 4 pp | +2.94 (SE 1.25), t 2.35 |
| Contrast where the model gap agrees / opposes steam (4+ pp) | +1.19 (2.51) / −2.21 (1.70) |

- **Kalshi mids fully reflect the close.** They sit 1.8–2.4 pp on the steam side of an open-line model and on top of a close-line model. This repeats the pregame finding (CLA-635, CLA-638) for in-play game lines.
- The lean survives inside the small-gap stratum, so it is not V837's flag. If it is real, it is closing-line continuation in the sharp book itself, which a maker copying the book will not remove.
- This universe gives t 2.0–2.4 where §2.2 gives 1.5–1.6. The difference is the first-observation rule (CLA-837 re-enters contracts on each margin bucket) and two fewer dates. I report the lower figures as primary.

---

## 3. Injury news × in-play window

Late-Out games (F6): 44 of the 108. Any Out seen inside 6 hours: 55 of 111.

| Window | Late Out, 20+ minutes (F6) | No news | Out seen inside 24 h | Unseen at tip (12 games) |
|---|---|---|---|---|
| **0–20 min** | **+0.93 (1.59); 1,432, 44 g** | −1.39 (1.46); 1,803, 56 g | −0.31 (1.72); 1,617, 50 g | +4.44 (2.09); 391 |
| 20–60 min | +0.89 (1.35); 1,721 | +0.02 (1.35); 2,133 | −0.42 (1.53) | +4.06 (1.67) |
| 60+ min | +0.26 (1.18); 2,330 | +1.05 (0.84); 3,002 | +0.12 (1.10) | +0.29 (1.80) |
| At tip | +1.23 (1.74); 1,133 | −1.63 (1.44); 1,446 | | |

Oriented, 0–20 minutes. Spread: net Out minutes against the contract's side of 20+. Total: Over counts as against.

| Against news | Neutral | With news |
|---|---|---|
| +0.19 (2.70); 593, 44 g | −1.08 (1.33); 2,285, 78 g | −0.56 (2.94); 618, 44 g |

- News games are not worse in any window. Outside E9 the F6 cell is +1.71 (SE 1.59).
- "Unseen at tip" means ESPN dated the note before tip but our snapshot first held it after. Those 12 games ran positive. News we had not yet seen did not cost anything on game lines.
- A small-news cell (an Out under 20 minutes) shows −5.84 (SE 5.48) on 8 games. It is noise and holds one E9 game.
- **Verdict:** this matches CLA-653, CLA-708 and CLA-767. News is a reason to wait for a fresh quote, not a reason to change p.

---

## 4. In-play own-market moves

### 4.1 Five-minute mid change (first observation per ticker, side, window and bucket; minute 5 onward)

| Move over 5 min | 0–20 min | 20–60 min | 60+ min | All windows |
|---|---|---|---|---|
| ≤ −4c | +1.53 (2.69); 302 | −2.81 (2.33); 648 | +2.23 (1.31); 1,393 | +0.60 (1.34); 2,562 |
| −4c to −1.5c | −0.93 (1.62); 942 | −0.81 (1.36) | +1.54 (0.97) | +0.28 (1.04); 4,949 |
| Flat | −0.56 (1.12); 2,297 | −0.52 (1.02) | +0.95 (0.70) | +0.13 (0.78); 9,471 |
| +1.5c to +4c | −0.99 (1.30); 1,521 | +0.92 (0.91) | +1.43 (0.73) | +0.75 (0.74); 6,952 |
| ≥ +4c | −0.87 (1.77); 871 | −0.05 (1.20); 1,892 | +1.34 (0.77) | +0.43 (0.75); 6,537 |
| No point 5 min earlier | −3.87 (4.13); 174 | +1.48 (1.58) | −0.17 (1.02) | −0.06 (0.90); 3,313 |

- Both date halves and the tight-quote subset (width ≤ 2c) show the same flat pattern.
- **Float-edge correction.** The packaging check found that moves of exactly 1.5c and 4c straddle the bucket edges in floating point. The "All windows" column is the re-run on integer half-cents (`c1_momentum_halfcent_check.json`). The per-window columns are the first run, where 2.8% of rows sit one bucket off. The null is the same either way.

### 4.2 Move since tip (first observation per ticker, side and window; minute 5 onward)

| Move since tip | 0–20 min | 20–60 min | 60+ min |
|---|---|---|---|
| Fell 5c+ | −1.83 (5.57); 80, 39 g | +0.92 (3.13); 184 | **−6.78 (4.16); 173, 65 g** |
| Within ±5c | −0.69 (1.14); 2,615 | −0.24 (1.30); 1,917 | +0.05 (1.48); 1,210 |
| **Rose 5c+ ("chase")** | **+1.17 (2.72); 259, 89 g** | −0.74 (1.55); 735, 108 g | +1.70 (0.99); 813 |
| No quote at tip | −1.70 (3.30); 306 | +0.73 (1.67) | +1.02 (0.98); 3,578 |

- **The chase lean is gone.** CLA-795 §3.4 saw −8.64 pp (14 legs, 5 games) at 0–20 minutes and −9.55 at 20–60. On the market, risers are calibrated in both windows.
- The mirror ("buy the dip") is no better: every early dip cell is inside one SE of zero.
- Late contracts that have fallen 5c+ since tip lean −6.8 pp (t −1.6). This overlaps CLA-837's late model-low tail and adds nothing new.
- **Verdict:** the current mid absorbs the in-play path. No momentum term, in either direction.

---

## 5. Staleness: did the quote follow the score?

Spread contracts, every row from minute 5 with a prior grid point (29,410 rows). The cushion is the lead from the contract's side minus the strike.

| State over the last 5 min | Rows (games) | Mean ask | Hit − ask (SE) |
|---|---|---|---|
| Quiet (cushion moved under 5 points) | 24,735 (108) | 0.930 | +0.27 (1.01) |
| 5+ against, quote fell 1c+ (**repriced**) | 2,175 (107) | 0.922 | +0.21 (1.62) |
| 5+ against, quote did not fall (**stale**) | 92 (38) | 0.967 | −2.12 (3.15) |
| Same, 60+ min | 40 (24) | 0.969 | −4.40 (5.58) |
| Stale, 20+ points of cushion left | 42 (20) | 0.970 | +3.00 (all 42 hit) |
| Stale, 10–20 points of cushion left | 40 (23) | 0.965 | −8.98 (7.05); hit 0.875 |
| Stale, under 10 points left | 10 (9) | 0.962 | +3.80 (all 10 hit) |
| 5+ for, quote rose 1c+ | 2,376 (108) | 0.944 | −0.59 (1.21) |
| 5+ for, quote did not rise | 32 (20) | 0.966 | +3.38 (all 32 hit) |

- **The market reprices 95.9% of adverse swings inside one 5-minute step**, and the repriced quote is calibrated.
- Stale-against quotes are deep rungs near 97c where a 5-point swing often barely matters. Their −2.1 pp is under one SE.
- The misses sit in the middle cushion band (10–20 points left: 5 misses in 40). That cut was made after looking, on 23 games, so it is a note for the shadow log, not a rule.
- The stale-for cell is not a boost: 32 hits of 32 at a 0.966 ask has probability 0.33 by chance, and its clustered SE is degenerate.
- **Float-edge correction.** The first run tested "fell by less than 1c" in floating point and filed 13 quotes that fell exactly 1c as stale (n 105, −3.02 pp, SE 3.75). The table is the re-run on integer half-cents, which I repeated myself after the packaging check found the edge.
- **Verdict:** `stale_vs_score` is a requote trigger. It is too rare (0.4% of rows) and too weak to block on. This supports CLA-795's rejection of the stale-quote explanation with a direct measurement.

---

## 6. Can any pre-tip input forecast the game shock?

Game-level mean residual in the first 20 minutes, 108 games.

| Group | Games | Mean | SD | Games ≤ −10 pp | E9 games |
|---|---|---|---|---|---|
| All | 108 | −0.77 | 11.17 | 24 (22%) | 9 |
| Line moved (spread 2+ or total 4+) | 54 | +1.08 | 9.34 | 12 | 4 |
| Quiet line | 54 | −2.61 | 12.46 | 12 | 5 |
| Late Out (F6) | 44 | +0.93 | 10.23 | 8 | 6 |
| No late Out | 64 | −1.93 | 11.62 | 16 | 3 |
| Moved and late Out | 26 | +2.39 | 8.26 | 4 | 3 |
| Quiet and no late Out | 36 | −3.33 | 12.51 | 8 | 2 |

- Shock games are common: about one game in five. The 14 worst include only two E9 games (IND@PHX −39.8, TOR@MEM −25.5). PHI@ORL Dec 14 (−29.2), CHI@MIA Dec 23 (−26.8) and MEM@NOP Dec 21 (−25.2) were as bad and held no placed early legs.
- Neither flag concentrates them. The moved-versus-quiet gap in means is 3.7 pp (t 1.74), and it points the opposite way from a "steam games are dangerous" rule.
- **Reading.** A typical 8-game slate has one or two games where the early market is 10+ pp wrong. Nothing on disk before tip says which.

---

## 7. Placed NBA in-play legs (`pl.jsonl`)

Orientation for a player or team leg: team steam = (−`dsp`) × (+1 home, −1 away), signed +1 for YES and −1 for NO. Full-game and half totals use `dtot`. 302 of the 465 legs have an orientation and a line.

| Window | Against steam | Flat | With steam | Late-Out game | No news |
|---|---|---|---|---|---|
| 0–20 min | −1.00 (5.57); 36, 6 g | −16.12 (5.56); 25, 3 g | **−8.43 (2.91); 37, 5 g** | −7.14 (1.57); 66, 6 g | −8.75 (8.84); 32, 3 g |
| 20–60 min | −10.78 (3.94); 37, 6 g | n 6 | +5.02 (4.58); 51, 6 g | −0.23 (4.23); 53 | −9.02 (9.90); 41 |
| 60+ min | +3.03 (3.18); 39 | −1.30 (9.64); 37 | +5.71 (3.52); 34 | +6.53 (3.72); 79 | −8.13 (3.85); 31 |
| All | −2.83 (3.09); 112, 17 g | −10.15 (6.92); 68, 8 g | +1.13 (2.98); 122, 16 g | | |

YES legs only: against −3.72 (SE 4.65, 54 legs), with +2.86 (SE 3.61, 77 legs).

- The early-window loss sits on the with-steam side and in both news groups. Steam and news do not explain it.
- The 20–60 minute split (−10.8 against, +5.0 with) is 6 games a side. It agrees in sign with §2 and proves nothing.

---

## 8. The live/sharp layer: timing, staleness checks, gate and boost

### 8.1 What each input may do

| Input | May change p? | May block? | May hold or requote? | Evidence |
|---|---|---|---|---|
| Start and phase (F1) | No | **Yes, fail closed** | — | CLA-745; unchanged |
| Two-sided width over 5c | No | **Yes** | — | −10.68 pp (SE 3.67), 61 games, §8.4 |
| Quote age | No | No | **Yes** | CLA-607, CLA-675, CLA-801 |
| Quote versus score (`stale_vs_score`) | No | No | **Yes** | §5: −2.1 (SE 3.15) |
| Sharp line age (Odds API 5M feed) | No | No | Marks steam `NOT_EVALUATED` | CLA-650: a blind gate must not read as PASS |
| `steam_align` | No | No (veto −0.91, SE 2.04) | Shadow flag; S887-1 boost in shadow | §2 |
| Injury news | No | No | **Yes: hold until the quote postdates the news** | §3; CLA-114 (Kalshi lags ESPN 10–20 minutes) |
| In-play momentum, minutes in play | No | No | No | §4; CLA-795 |

### 8.2 Timing and staleness thresholds

| Check | Pregame leg | Explicit in-play request |
|---|---|---|
| Start | Verified start; refuse at or after start − 60 s unless `live_request_id` is set (F1) | `live_request_id` required; phase recomputed at submit from min(ESPN start, Odds API `commence_time`) |
| Kalshi quote age | ≤ 120 min at pool build (CLA-675); re-read at submit | ≤ 90 s at submit |
| Sharp line age | Our own fetch time ≤ 600 s (two polls of the 5M feed). Do not use the feed's `last_update`: it is the poll stamp (CLA-705). Record `line_changed_at` as the first fetch where the value differed | Same; pre-tip line frozen at tip |
| Steam window | Open to latest pre-tip line, spread 1.0 and total 2.0 points | Open to the line frozen at tip |
| Injury snapshot age | ≤ 30 min, else `HOLD_NEWS_STALE` (snapshots stopped Dec 27 4:45 PM PT, CLA-808, so this must fail to a hold, not a pass) | Logged only |
| News hold | A status change for the leg's player or a 20+ minute teammate: hold until a Kalshi quote stamped ≥ 20 min after `tseen`, then requote | Logged only |
| Score staleness | — | Cushion fell 5+ points since the previous read and the mid fell under 1c: requote once after 60 s |

### 8.3 Pseudocode (the executed reference is `s1_shadow.jq`; the Python port is unexecuted)

```python
def live_sharp_gate(leg, quote, game, sharp, inj, now):
    out = dict(schema="cla887.live_sharp_inplay.v1", action="PASS", shadow_flags=[])
    # 1. F1 start check (CLA-745), unchanged and fail-closed
    phase = phase_at_submit(game.start_espn, game.start_oddsapi, now)
    if phase is None or (phase == "IN_PLAY" and not leg.live_request_id):
        return {**out, "action": "BLOCK_START"}
    # 2. quote shape
    if quote.yes_ask is None or quote.no_ask is None:
        return {**out, "action": "BLOCK_ONE_SIDED"}
    w = quote.yes_ask + quote.no_ask - 1
    if w > 0.0501:
        return {**out, "action": "BLOCK_WIDTH", "w_quote": w}
    # 3. quote freshness
    max_age = 90 if phase == "IN_PLAY" else 7200
    if now - quote.ts > max_age:
        return {**out, "action": "REQUOTE_STALE_QUOTE"}
    if phase == "IN_PLAY" and leg.mkt == "SPREAD" and quote.prev is not None:
        if leg.cushion - quote.prev.cushion <= -5 and quote.mid - quote.prev.mid > -0.01:
            return {**out, "action": "REQUOTE_STALE_SCORE"}
    # 4. sharp steam: flag only
    if sharp is None or now - sharp.fetched_at > 600:
        out["steam_align"] = "NOT_EVALUATED"
    else:
        pts = steam_pts(leg, sharp.open, sharp.pretip)           # section 1 definition
        thr = 1.0 if leg.mkt == "SPREAD" else 2.0
        out["steam_align"] = "WI" if pts >= thr else "AG" if pts <= -thr else "FL"
        if phase == "IN_PLAY" and leg.minutes_in_play < 60 and out["steam_align"] != "FL":
            out["shadow_flags"].append("STEAM_WITH" if pts > 0 else "STEAM_AGAINST")
    # 5. injury news: hold, never re-price
    if phase == "PREGAME":
        if inj is None or now - inj.snapshot_ts > 1800:
            return {**out, "action": "HOLD_NEWS_STALE"}
        t_news = inj.latest_change_ts(leg.player, leg.team, min_teammate_minutes=20)
        if t_news is not None and quote.ts < t_news + 1200:
            return {**out, "action": "HOLD_NEWS"}
    out["news_flag"] = inj is not None and inj.out_minutes_last_6h(game) >= 20
    return out        # p stays the current two-sided mid; no offset from any live input
```

Standing rules sit outside this function and are unchanged: Protected Picks on every ticket; `*PROT` on every YES player prop; `*PROT` YES needs 96c+; if a safer rung is capped, switch players, never tighten the rung; no NCAAB legs on live tickets.

### 8.4 Executed shadow stage (13,408 contracts, Dec 11–26)

| Action | Contracts (games) | Hit | Ask | Hit − ask (SE) | Brier (ask) |
|---|---|---|---|---|---|
| `PASS` | 13,192 (108) | 0.914 | 0.912 | +0.27 (0.71) | 0.07665 |
| `PASS`, 0–20 min | 3,488 (108) | 0.906 | 0.913 | −0.72 (1.08) | 0.08344 |
| `PASS`, 20–60 min | 4,103 (108) | 0.912 | 0.910 | +0.14 (0.97) | 0.07927 |
| `PASS`, 60+ min | 5,601 (108) | 0.922 | 0.912 | +0.99 (0.63) | 0.07050 |
| `BLOCK_WIDTH` | 202 (61) | 0.792 | 0.899 | **−10.68 (3.67)** | 0.17408 |
| `REQUOTE_STALE_SCORE` (first observations only) | 14 (6) | 0.857 | 0.957 | −10.0 (11.2) | 0.12384 |

Flags on the same rows: `steam_align` AG 4,140, FL 4,360, WI 4,908; `news_flag` true on 5,483.

Reliability of `PASS` rows in the first 20 minutes (ECE 0.008):

| Ask bin | Contracts | Mean ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|
| 0.85–0.90 | 1,334 | 0.868 | 0.862 | −0.63 (1.50) |
| 0.90–0.93 | 652 | 0.910 | 0.911 | +0.12 (1.32) |
| 0.93–0.95 | 500 | 0.935 | 0.930 | −0.51 (1.35) |
| 0.95–0.97 | 502 | 0.955 | 0.942 | −1.29 (1.22) |
| 0.97–0.99 | 500 | 0.975 | 0.958 | −1.67 (1.15) |

The 95–99c shortfall of 1.3–1.7 pp in the early window is the same one CLA-795 §2.2 reported. No live input in this pass removes it.

### 8.5 Shadow schema `cla887.live_sharp_inplay.v1`

Rows nest under key `cla887` beside `cla745`, `cla795` and `cla837` in `research/live_sharp_gate/shadow/<slate>.jsonl`. The executed sample is `CLA-887_scripts/shadow_cla887_dec11_26.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate`, `game`, `e`, `ticker`, `side`, `cls` | str | Identity |
| `minutes_in_play`, `window` | int, str | Wall-clock minutes from tip; `a0_20`, `b20_60`, `c60p` |
| `ask`, `mid`, `w_quote` | float | Quote at the decision time |
| `steam_pts`, `steam_align` | float, str | §1 definitions; `NA` in the backtest when a line is missing, `NOT_EVALUATED` live when the sharp line is older than 600 s |
| `sharp_age_s`, `quote_age_s`, `inj_age_s` | int | Live only: ages from our own fetch times |
| `news_out6_n`, `news_out6_min`, `news_flag` | int, float, bool | Out events and projected minutes seen inside 6 hours of tip |
| `mom5`, `tip_move` | float or null | Telemetry only |
| `stale_vs_score` | bool | §1 definition |
| `action` | str | `PASS`, `BLOCK_START`, `BLOCK_ONE_SIDED`, `BLOCK_WIDTH`, `REQUOTE_STALE_QUOTE`, `REQUOTE_STALE_SCORE`, `HOLD_NEWS`, `HOLD_NEWS_STALE` |
| `shadow_flags` | list | `STEAM_WITH`, `STEAM_AGAINST`, `NEWS_OUT6` |
| `outcome`, `res` | int, float | Filled at grading |

Nightly KPIs from these rows: `PASS` hit − ask by window; the with-minus-against steam contrast; share of holds that cleared before start; count of `NOT_EVALUATED` rows.

---

## 9. Lane impact

| Lane | What this pass says |
|---|---|
| **`*PROT` star floors** | No steam or news adjustment to p. Placed YES legs lean with steam (+2.86 with, −3.72 against) at well under one SE, the same sign as S869-1. Keep 96c+ and switch players. New timing rule for review: do not submit a floor while a status change for that player or a 20+ minute teammate is under 20 minutes old; wait for the next quote |
| **Right-tail breakouts** | Not testable: no 30–70c in-play YES legs exist in the grid or the placed set |
| **Tail-total and tail-spread boosters** | Steam contrast on spread NO is +1.12 (SE 1.54) and on total NO Over +0.66 (SE 2.13). No steam gate on boosters. They stay pregame, independent and verified-start. In play, only the width block applies |
| **Dabble 16-leg** | Dabble has no placement clock, so nothing here is scorable on slips. The hold rule gives a build order: finalize after the injury report, requote, then fill exactly 16 legs from legs whose quote postdates the last status change |
| **Combo multiplier efficiency** | No live input changes any leg's p, so posted multiples do not change. One game in five runs 10+ pp wrong early and no flag finds it, so in-play legs buy variance at a fair price, not edge. Existing game and entity caps already bound that |
| **Pre-bet and post-mortem auditing** | Add `steam_align`, `news_flag`, `stale_vs_score` and the three ages to the pre-bet snapshot. In the post-mortem, report in-play misses by flag beside CLA-795's game-shock split. On this sample the flagged and unflagged shares are equal (12 of 54 each for line moves) |

---

## 10. Promotion criteria

| Item | Criterion | Status |
|---|---|---|
| F1 start check | CLA-745 §9 | Ready for review (correctness); unchanged |
| F2 minute veto | CLA-795 §6 | Rejected; unchanged |
| **Steam veto** (block against-steam in play) | — | **Rejected**: −0.91 pp (SE 2.04) forward |
| **Steam offset on the mid** | Beats the mid on forward Brier by more than 2 SE on 60+ unseen games | Not met (t −0.78) |
| **S887-1 with-steam boost** | Preregistered: NBA in-game spreads and totals, ask 0.90–0.99, first 60 minutes, first observation per ticker, side and window, thresholds 1.0 and 2.0 points from open to the line frozen at tip, width ≤ 5c. On 60+ unseen games, with-steam contracts must run ≥ +2.0 pp vs the ask at t ≥ 3.0, and the with-minus-against contrast vs the mid must be ≥ +2.0 pp at t ≥ 3.0 | Shadow. Now +1.62 (t 1.26) on all 14 dates and +2.54 (t 2.44) on the 12 test dates; contrast +1.52 (t 1.40) |
| **News as an accuracy gate** | — | **Rejected**: +0.93 (SE 1.59) in news games |
| News hold and requote | Timing rule, no edge claim. Promote with F1 once 7 shadow slates show every hold cleared or expired before start | Shadow |
| **In-play momentum, chase or dip** | — | **Rejected**: all five buckets within ±0.8 pp |
| `stale_vs_score` block | Re-open only if 300+ stale-against events on unseen games run ≤ −5 pp at t ≤ −3 | Requote telemetry. Now −2.12 (SE 3.15), n 92 |
| Width block in play | CLA-781 | Kept as an execution guard. −10.68 here is the same games as CLA-795 and CLA-837, so it is not new evidence |

**Multiple testing.** This pass has 10 primary looks and about 330 descriptive cells (`CLA-887_scripts/multiple_testing_ledger.jsonl`). The CLA-641/671/704/745/795/837/887 family is now about 610 looks, and Holm needs |t| ≈ 3.9. The largest primary |t| is 2.44 (S887-1 on the walk-forward test dates; 1.26 on all dates). The largest descriptive |t| is 2.9 (strong with-steam cells against the ask, which include the window level). Nothing passes.

---

## 11. Limitations

- **The steam source is ESPN `pickcenter` open and close, not the Odds API 5M feed itself.** The feed's parquet is zstd and unreadable in this runner. ESPN's close was not audited against a book. Four games (three on Dec 25) carry what looks like a live line stored as the close (§2.2); dropping them does not change the result (+2.01 against +1.72). A live gate must take the pre-tip line from our own timestamped fetch, never from this field. The tip check in §2.4 (Kalshi mid equals the close-based model) argues against broad post-tip contamination.
- **The injury log is ESPN notes as our snapshots saw them.** CLA-708 measured a median detection lag of 128 minutes and CLA-797 found 60% of records missing on some dates. §3 can show that seen news did not hurt; it cannot rule out an effect from news we never captured.
- **Same games as CLA-795 and CLA-837.** The features are new; the outcomes are not. The walk-forward is chronological inside Dec 11–26, and no unseen slate was added.
- **NBA game lines only.** No in-game prop quotes are on disk, and NFL and NHL in-play legs still have no market control. The placed-leg prop orientation in §7 uses team spread steam as a proxy.
- **The grid has 5-minute resolution.** `stale_vs_score` and `mom5` are measured over 5-minute steps, so a quote that lagged for 30–60 seconds is invisible here. The 90-second live threshold in §8.2 is a design value, not a fitted one.
- **First observations.** The shadow file keeps one row per ticker, side and window, so it holds 14 `REQUOTE_STALE_SCORE` rows against 92 stale events in the all-rows pass of §5. Use §5 for the size of that population.
- **Stage defects found by the packaging check** (`CLA-887_scripts/README.md`, D1–D9). The ones that matter:
  - `s1_shadow.jq` and `a3`/`a4` compare price moves in floating point. The corrected cells are in §4.1 and §5; none of the 14 shadow stale rows is an edge row. A v1.1 stage should compare integer half-cents.
  - 6.0% of in-band rows from minute 5 have no previous grid point in the 0.80–0.99 file, so `mom5` and `stale_vs_score` are blind there. Blind is not the same as clean.
  - 2,790 of the 13,408 shadow rows are quotes standing at tip (`minutes_in_play` 0), labelled as the 0–20 window by CLA-795's convention. A live gate must take phase from the trusted clock.
  - The Kalshi-to-ESPN team map covers six codes. It mapped every Dec 11–26 row, but an unmapped code would be read as the away team; add a hard check before any live use.
- **The Python port and its 17 tests are unexecuted.**

## 12. Reproduction

Programs, check values and file descriptions are in `research/claude_architect/reports/CLA-887_scripts/README.md`. Paste each jq body inline from the repo root.

| File | What |
|---|---|
| `steam_raw.jsonl`, `g887.jsonl` | DraftKings open and close per game; game table with steam and news flags (111 games) |
| `f887.jsonl` | 65,122 in-band contract rows with the previous grid point's quote and cushion |
| `a1`–`a9` `.json` and `.jq` | Steam cells, news cells, momentum, staleness, steam contrast, game-shock flags, placed legs, model-gap overlap, walk-forward, each with its program |
| `a10_s887_prereg_cell.json` and `.jq` | The S887-1 cell on all 14 dates, robustness cuts and the four suspect games |
| `c1`–`c3` `.json` | Half-cent re-runs of the momentum and staleness cells; stale rows by cushion |
| `s1_shadow.jq`, `s1_summary.jq`, `shadow_cla887_dec11_26.jsonl` | Shadow stage, its summary pass and 13,408 executed rows |
| `cla887_live_sharp_inplay.py`, `test_cla887.py`, `fixtures.jsonl` | Unexecuted port, 17 tests and 15 real fixture rows |

Related briefs:
- CLA-795, CLA-837, CLA-745, CLA-704, CLA-671, CLA-641 (parents);
- CLA-869, CLA-872, CLA-875, CLA-876 (steam direction on props and game lines);
- CLA-653, CLA-689, CLA-708, CLA-767 (news timing);
- CLA-781 (width block); CLA-635, CLA-638 (steam absorbed by the mid);
- CLA-114 (Kalshi lags ESPN news); CLA-705 (Odds API poll stamp).
