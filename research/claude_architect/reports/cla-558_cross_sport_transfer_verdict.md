# CLA-558: Cross-sport transfer of the 2026-12-24 discovery "Verdict"

**Worker:** Claude Architect, worker 8. **Run:** 2026-12-28, 02:11–02:40 PT. **Mode:** research only, under the Dec 27 12:36 PM PT hard override (no live bets, no live model or production edits). Nothing here changes a ticket.
**Source heading:** `research/discovery/2026-12-24_discovery.md:37-38`, quoted: *"No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses that match our existing gaps."*
**Extracts and prototype:** `research/claude_architect/reports/CLA-558_scripts/`, described in its `README.md`. The prototype is `cla558_horizon_markup_shadow.py` and was never executed.
**Tooling:** inline one-line `jq` only. The runner asks for approval before `python3`, so no Python ran. No SQLite database was opened. Every input is an earlier jq extract, and none of them contains games dated 2026-12-27 or later.

---

## 0. Verdict

**The Verdict transfers to all six sports, and "no new edge" holds in every one. The study promotes nothing.**

| Claim in the Verdict | Measured across sports in this brief | Status |
|---|---|---|
| Leg calibration depends on horizon (Le, arXiv 2602.19520) | **Kalshi, 0–24 h before start.** NBA, NCAAB and NHL tight-quote gaps stay within ±1 pp of the mid at every checkpoint. On the same legs, an early quote's Brier is never worse than the 10-minute quote by more than 0.0005, and no difference is significant. Walk-forward horizon Platt minus pooled Platt is within 1 SE in each sport. | **Null in every tracked sport** |
| (same, sportsbook open vs close) | **NCAAB opening moneylines are underconfident.** Slope is 1.26 (SE 0.08) at open against 1.06 at close. Favourites at 90%+ at open: open 95.1, close 97.2, hit 97.8 (n 498), with the same sign in both halves. The close removes it, and a walk-forward recalibration of the open does not beat the raw open (+0.0005 Brier, SE 0.0017). **NCAAF, MLB, NBA:** no horizon slope (MLB 0.96 open vs 0.93 close; NCAAF 0.84 vs 0.78, SE 0.2). | Real at open in NCAAB only; we don't bet openers, and NCAAB is banned from live tickets → shadow label S558-1 |
| Parlay markup grows with leg count (Moshrefi, arXiv 2607.14430) | **Real tickets (339).** Once the fixed ask-product curve is applied, ln(leg count) adds nothing in any sport: NBA −0.04 ± 0.05, NFL +0.07 ± 0.08, NCAAB −0.13 ± 0.07. NHL is +0.28 ± 0.11, but it disappears once the same-game share is added (+0.03 ± 0.10). In-sample, the same-game share carries the leftover markup (NHL +1.55 ± 0.30, NBA +0.80 ± 0.18, NFL +0.09 ± 0.24). Walk-forward, neither a same-game term nor a per-sport term beats the fixed curve: MAE 0.3317, against 0.3433 with the term and 0.3398 per sport. | **Null beyond the existing curve** |
| Calibration breaks down near expiry | **Placed 85c+ legs by lead from placement to start.** No sport shows a monotone lead gradient. NBA in-play is −3.4 pp (SE 1.7, 277 legs, 20 games), which repeats CLA-185/187 (untagged after-tip −6.2 pp). NHL and NCAAB in-play cells are too small to read. | Already-known process rule (no untagged in-play legs); not a calibration model |

**What this means for each leg:**
- The mid is still the leg probability at every lead under 24 hours, in every sport we can measure. Placing early after injury checks costs nothing measurable.
- The booster side we actually sell, NO on the extreme Over tail, has the same tail rate whether it is anchored to the open or the close line. That holds in all four sports with open lines: NBA 5 vs 3 discordant games, NCAAB 24 vs 22, NCAAF 5 vs 5, MLB 65 vs 67.
- Under-tail anchors do go stale. In NBA, 12 games fell below the open line minus 20 points but not below the close line minus 20; the reverse never happened. This is why the shadow flag F558-B tells the builder to recompute a booster cushion from the latest line.

**Measurements behind this verdict:**
- About 150 looks in total, recorded in the multiple-testing ledger (§8).
- The largest single effect is the NCAAB open-favourite gap, at z ≈ 2.8. It is not tradeable: we don't bet the open, and NCAAB is banned from live tickets.
- The only walk-forward "win" is the NCAAF open-line Platt: −0.0018 Brier, SE 0.00085, z −2.1, on 163 games. It falls below the Bonferroni bar of z ≈ 3.6 and is not promotable.

---

## 1. What the Verdict claims, and what was already known

The Dec 24 scout found no new edge. It cited two papers as support for gaps we already track:

1. **Moshrefi, arXiv 2607.14430.** Kalshi cross-game parlays are priced above the product of their leg prices, and the markup grows with leg count. Leg calibration also departs from perfect in the last minutes before expiry.
2. **Le, arXiv 2602.19520.** Sports calibration slope is near 1 at short horizons and about 1.74 beyond a month. About half of the raw variation in slope is noise.

Two earlier briefs already validated this heading on pooled data and rejected it:
- CLA-187 tested horizon-specific Platt and the leg-count step markup.
- CLA-185 tested checkpoint shifts.

Their golden values are in `CLA-187_scripts/README.md`. For example, horizon Platt minus pooled Platt on the as-of view is −0.000003 (SE 0.000007), and the leg-count step loses to a hinge in u by z 2.9.

**CLA-558's job is narrower: does any sport behave differently from the pool?** Two kinds of evidence would count:
- one sport with a real horizon gradient, which pooling could hide;
- a sport-specific leg-count markup.

Either would be a transfer worth acting on. Sportsbook open-vs-close lines extend the horizon test to NCAAF and MLB, where no Kalshi tracker exists.

---

## 2. Data

| Sport | Kalshi horizon panel | Sportsbook open + close | Real tickets / placed legs with lead |
|---|---|---|---|
| NBA | `CLA-187_scripts/asof.jsonl`: 14,341 player-prop legs, Dec 3–25, quote in force at 10 min, 1 h, 3 h, 6 h, 12 h, 24 h | `CLA-085_scripts/nba_feat.jsonl`: 344 games 2026-27 (open/close total and spread; no moneyline) | 182 NBA-dominant tickets; 2,678 unique placed 85c+ legs × lead |
| NCAAB | same file: 14,626 game-line legs (moneyline, spread, total), Dec 3–23 | `CLA-044_scripts/analysis_2027.jsonl`: 2,065 moneyline and 2,233 total games, Nov 1 – Dec 23 (DraftKings) | 17 tickets; 401 placed legs (live-banned class) |
| NHL | same file: 2,136 player-points legs, Dec 3–21; **no quote ≥ 12 h** | none on disk (`CLA-084_scripts/feat.jsonl` has a single line, no open) | 51 tickets; 573 placed legs |
| NFL | **none** (the forward tracker does not log NFL) | none (`CLA-086_scripts/nfl_raw.jsonl` is nflverse close only) | 32 tickets; no placed legs with a joinable kickoff |
| NCAAF | none | `CLA-062_scripts/gx.jsonl`: 307 moneyline and 311 total games, Oct 27 – Dec 26 2026 | 1 ticket in walk-forward test |
| MLB | none (off-season) | `CLA-046_scripts/sbr_clean.jsonl`: 10,453 games, 2021 – Aug 2025 (no-vig open/close moneyline, open/close total) | none |

**Definitions used throughout:**
- **Tight quote:** ask − bid ≤ 0.0501. This follows the CLA-185 float trap.
- **Mid:** (ask + bid) / 2.
- **Gap:** hit − mid. SEs are clustered by ESPN game id for Kalshi rows and by date for sportsbook and ticket rows.
- **Brier:** mean (y − p)².
- **Favourite-by-open leg:** the side the opening line makes the favourite. Its outcome is scored against both the open and the close probability of that same side, so the open-time decision never uses the close.

---

## 3. Results

### 3.1 Kalshi horizon by sport (t1, t2)

Tight 80c+ quotes, as-of view: the quote in force at each checkpoint.

| Sport | Band | 10 min | 1 h | 3 h | 6 h | 12 h | 24 h+ |
|---|---|---|---|---|---|---|---|
| NBA | 90c+ | +0.1 (0.5) n 3,422 | +0.1 (0.5) | −0.1 (0.5) | +0.4 (0.5) | −0.9 (0.8) n 1,034 | −1.1 (2.6) n 191 |
| NBA | 80–90c | 0.0 (0.5) n 5,264 | 0.0 (0.5) | +0.3 (0.6) | −0.1 (0.6) | −1.2 (0.9) | +1.2 (3.0) |
| NCAAB | 90c+ | +0.3 (0.4) n 5,590 | +0.2 (0.4) | 0.0 (0.5) | −0.4 (0.5) | −0.5 (0.7) | **+1.7 (1.3) n 149** |
| NCAAB | 80–90c | −0.3 (0.7) | −0.2 (0.7) | −0.2 (0.7) | −0.9 (0.8) | −0.6 (1.1) | +3.2 (3.4) n 100 |
| NHL | 90c+ | 0.0 (1.4) n 470 | +0.4 (1.4) | −0.3 (1.6) | −0.4 (1.8) | — | — |
| NHL | 80–90c | **+2.6 (1.4)** n 876 | +2.5 (1.4) | +3.4 (1.4) | +3.8 (1.5) | — | — |

Cells show gap in pp (game-clustered SE). n is given in the first cell of each row and for small cells.

**What the table shows:**
- **Shape is flat in every sport.** No sport has a slope across checkpoints. The 12 h dip in NBA and NCAAB (−0.5 to −1.2) matches CLA-187's pooled −0.8 and stays inside 1.5 SE.
- **NHL 80–90c sits about 3 pp above the mid at every lead.** This is a level effect, not a horizon effect. It matches the known NHL points NO under-pricing (CLA-544 S544-2, CLA-545). This brief adds nothing to that lead.
- **NCAAB 24 h+ favourites are +1.7 (SE 1.3, n 149).** That is the same sign as the sportsbook open-underconfidence in §3.2, but too small to test.

**Paired early vs 10-minute quotes, same legs (t2).** The table shows Brier(early) − Brier(10 min) ×10⁴, with SE:

| Sport | 1 h | 3 h | 6 h | 12 h | 24 h+ |
|---|---|---|---|---|---|
| NBA | +1.2 (0.8) | +0.8 (1.5) | −1.7 (1.8) | +2.0 (2.7) | +0.4 (5.2) |
| NCAAB | +0.4 (0.7) | +1.7 (1.2) | +0.6 (1.7) | +4.2 (3.1) | +4.6 (7.4) |
| NHL | +0.5 (1.0) | −0.8 (1.8) | −3.1 (2.2) | — | — |

Waiting until 10 minutes before start buys at most 0.0005 Brier, and no cell is significant. For a 93c leg, that is under 0.1 pp of hit probability. Early placement after injury checks remains safe in all three sports, which agrees with CLA-398.

**Walk-forward horizon calibrators by sport.** These use the CLA-187 P3 fits re-scored per sport on tight 90c+ test rows, Dec 9–25.

| Sport | Test legs | Brier at mid | Horizon Platt − pooled Platt | Horizon offset − mid | Pooled Platt − mid |
|---|---|---|---|---|---|
| NBA | 3,711 | 0.07056 | −0.000005 (0.000013), 6/11 days | +0.000016 (0.000009) | +0.000070 (0.000027) |
| NCAAB | 4,488 | 0.05585 | −0.000002 (0.000008), 7/14 | +0.000028 (0.000036) | +0.000046 (0.000047) |
| NHL | 343 | 0.06285 | +0.000013 (0.000020), 5/8 | +0.000132 (0.000091) | +0.000083 (0.000089) |

**Every fitted calibrator loses to the raw mid in every sport.** No sport hides a horizon gradient behind the pooled null.

### 3.2 Sportsbook open vs close by sport (t3, t4, t4b)

**Moneyline legs: favourite by open line**

| Sport | Games | Slope at open (SE) | Slope at close (SE) | Brier open − close | ≥ 80% at open: open / close / hit | ≥ 90% at open: open / close / hit | Walk-forward open Platt − raw open |
|---|---|---|---|---|---|---|---|
| NCAAB | 2,065 (53 dates) | **1.262 (0.082)** | 1.058 (0.070) | +0.00104 (0.00087) | 91.5 / 93.9 / 93.6 (n 801) | **95.1 / 97.2 / 97.8 (n 498)** | +0.00049 (0.00167), 1,015 games |
| NCAAF | 307 (36) | 0.843 (0.230) | 0.782 (0.194) | +0.00074 (0.00359) | 86.2 / 85.6 / 84.1 (n 69) | 93.2 / 91.6 / 92.9 (n 14) | −0.00181 (0.00085), 163 games |
| MLB | 10,453 (834) | 0.957 (0.088) | 0.932 (0.079) | +0.00044 (0.00025) | none | none | +0.00019 (0.00013), 5,195 games |

The NCAAB open-favourite gap holds in both halves:
- **≥ 90% at open:** +2.9 (SE 1.3, n 293) in Nov 1–26 and +2.5 (SE 1.5, n 205) in Nov 27 – Dec 23.
- **≥ 80% at open:** +1.5 and +3.0.

The close carries the information: the close gap is +0.5 and +0.9. So the opening NCAAB favourite is cheap and the market closes the gap before tip. That is Le's long-horizon slope above 1, compressed into one or two days.

**Why it is not actionable:**
- We buy Kalshi near the close, where the tracker shows the NCAAB mid is calibrated (+0.3 at 10 min).
- NCAAB legs are excluded from live tickets.
- The walk-forward Platt still fails, because the same fit lowers mid-priced favourites (open 50–70%: open 59.1, hit 56.3).

The finding stays as shadow label **S558-1**.

The NCAAF walk-forward improvement (z −2.1) rests on 163 games across 18 late-season and bowl dates (Nov 20 – Dec 26), and the slope's SE is 0.2. It is noise until a second season.

**Totals residuals and tails**

| Sport | Games | Mean move open → close | SD vs open | SD vs close | K | Over-tail open / close | Under-tail open / close | Discordant over (open-only / close-only) | Discordant under |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 344 | 2.36 | 17.88 | 17.44 | 20 | 12.2 / 11.6 | **14.0 / 10.5** | 5 / 3 | **12 / 0** |
| NCAAB | 2,233 | 2.19 | 16.97 | 16.75 | 20 | 11.1 / 11.0 | 11.2 / 11.2 | 24 / 22 | 34 / 32 |
| NCAAF | 311 | 2.53 | 15.34 | 14.65 | 17 | 14.8 / 14.8 | 13.5 / 11.6 | 5 / 5 | 11 / 5 |
| MLB | 10,453 | 0.29 | 4.42 | 4.39 | 4.5 | 15.5 / 15.6 | 10.3 / 10.0 | 65 / 67 | 104 / 74 |

**Spreads.** Residual SD vs open and close is 14.32 vs 14.17 in NBA and 15.77 vs 15.70 in NCAAF.

**What the totals show:**
- **The open line is only 0.7–4.7% noisier than the close.** For a tail booster, this horizon effect is small compared with the cushion choice.
- **Over-tails show no open/close discordance anywhere.** NO-Over extreme boosters are horizon-neutral.
- **Under-tails anchored at the open are fatter in NBA (12 vs 0, two-sided sign test p ≈ 0.0005), NCAAF (11 vs 5) and MLB (104 vs 74).** This is mechanical: a game can fall below the open line minus K but not below the close line minus K only when the line dropped, and the drop was informative. CLA-185 found the same on Kalshi, where 2c+ falls were confirmed. The practical rule is to recompute any cushion from the latest line (flag F558-B). It is not a new booster.

### 3.3 Leg-count markup by sport (t5, t6)

Data: 339 real Kalshi combo tickets, Sep–Dec 26, from the CLA-187 P4 table. Each ticket's `yv` = ln(fee-stripped price / ask product). The residual is `yv` minus the fixed CLA-079 curve in u = −ln(ask product).

| Dominant sport | Tickets | Median legs | Mean residual | ln n slope alone (SE) | ln n slope with same-game share (SE) | Same-game share slope (SE) |
|---|---|---|---|---|---|---|
| NBA | 182 | 33 | −0.073 | −0.037 (0.047) | −0.187 (0.057) | **+0.802 (0.184)** |
| NHL | 51 | 24 | **+0.324** | +0.279 (0.109) | +0.031 (0.095) | **+1.552 (0.297)** |
| NFL | 32 | 22 | −0.118 | +0.071 (0.076) | +0.060 (0.082) | +0.092 (0.238) |
| NCAAB | 17 | 31 | −0.256 | −0.127 (0.071) | −0.279 (0.077) | +1.279 (0.472) |
| Mixed (no sport > 50%) | 56 | 33 | +0.115 | +0.208 (0.128) | −0.076 (0.136) | +1.004 (0.272) |
| All | 339 | — | — | — | −0.060 (0.041) | +0.519 (0.107) |

**Two in-sample results:**
- **No sport shows Moshrefi's cross-game leg-count markup beyond the ask-product curve.** Once same-game concentration is controlled, the ln n slope is zero or negative everywhere.
- **The leftover price is a same-game charge.** It is largest in NHL and smallest in NFL, consistent with CLA-548 (+2.0% per same-game leg) and with the NHL fill premium S546-1.

**Walk-forward (t6).** The test starts at the 11th distinct date and covers 283 tickets over 32 days, with fits refit daily on earlier tickets.

| Model | MAE of ln markup |
|---|---|
| Flat median | 0.5349 |
| **Fixed curve in u (current)** | **0.3317** |
| Curve + training mean | 0.3417 |
| Curve + pooled same-game share | 0.3433 |
| Curve + per-sport same-game share | 0.3398 |

Comparisons:
- **Pooled same-game share vs curve + training mean:** +0.0016 (SE 0.0096).
- **Per-sport vs pooled:** −0.0036 (SE 0.0170).

The in-sample same-game slope does not survive walk-forward: same-game share is collinear with u. Per-sport terms add nothing. **Multiplier efficiency is decided by the ask product and the credit band (CLA-547), not by leg count or by sport.**

### 3.4 Placement lead by sport (t7)

Data: placed legs with a real ask of 85c or more, unique by (market, side, lead bucket).

| Sport | In play | 0–1 h | 1–3 h | 3–6 h | 6 h+ |
|---|---|---|---|---|---|
| NBA | **−3.4 (1.7)** 277 legs / 20 games | +0.2 (1.2) 887 | +0.5 (1.2) 863 | −2.4 (1.4) 535 | +0.1 (2.0) 116 |
| NHL | −2.4 (7.1) 44 | −1.9 (2.6) 104 | +1.6 (2.5) 162 | +0.3 (2.9) 205 | −3.0 (5.1) 58 |
| NCAAB | +4.7 (3.0) 45 | −0.3 (4.5) 75 | −1.6 (2.7) 160 | +4.0 (2.9) 90 | −16.5 (8.7) 31 |

Cells show hit − ask in pp (game-clustered SE).

- **No sport shows a monotone lead gradient.** The only stable cell is the known NBA in-play deficit.
- **Moshrefi's last-minutes step cannot be tested on any sport.** Only 26 tight quotes fall inside the last 10 minutes (CLA-187 trap).
- **NFL, NCAAF and MLB have no joinable placed-leg leads.**

---

## 4. Per-sport transfer: analog, data, expected effect, test plan

| Sport | Analog of the Verdict idea | Data now | Measured / expected effect on leg hit probability | Test plan (frozen now, scored when Blaine unseals Dec 27+) |
|---|---|---|---|---|
| **NBA** | Kalshi player-prop quote vs lead (10 min – 24 h); book total/spread open vs close; ticket markup vs leg count | Strong for horizon (14,341 legs); 344 games open/close; 182 tickets | 0 at every lead (±1 pp); in-play untagged −3.4 pp; under-tail stale anchor 12/0 (mechanical) | Score F558-A and F558-B flags on Dec 27+ placed legs. Pass requires flagged hit − ask ≤ −3 pp with t ≤ −3 on ≥ 150 flagged legs |
| **NFL** | Kalshi NFL props/lines vs lead; book open vs close; Thursday/Sunday/Monday window | **None on disk**: tracker does not log NFL; nflverse close only | Expected ≈ 0 (most liquid market; mean line moves ~1 pt) | (1) Research brief to add read-only NFL quote capture to a research copy of the tracker. (2) Open/close spreads and totals from `data/odds_hist.db` (read-only, per runbook) in a brief that explicitly allows it. (3) Same t1/t2 tables. Pass requires the same bar as NBA |
| **NHL** | Kalshi points legs vs lead (no ≥ 12 h quotes); goalie-confirmation time as the news horizon | 2,136 legs; no book open lines; 51 tickets | Horizon 0; level +2.6–3.8 at 80–90c at all leads (existing S544-2 lead, not horizon); NHL same-game markup +1.55 in-sample (S546-1) | Split NHL legs by quote time before or after the ~2:30 PM PT goalie report, and test the gap difference. Pass requires t ≥ 3 on ≥ 400 legs. This needs goalie-confirmation timestamps (`CLA-110` goalie table) |
| **NCAAB** | Kalshi game lines vs lead; DraftKings open vs close | Strong: 14,626 legs; 2,065 moneyline and 2,233 total games | Book open favourites ≥ 90% underpriced 2.7 pp (z ≈ 2.8, both halves); gone at close; Kalshi 24 h+ +1.7 (SE 1.3). **Live-banned** | Shadow S558-1 label only. Forward requirement: Kalshi NCAAB moneyline 90c+ quoted ≥ 12 h before tip hit − mid ≥ +1.5 pp with t ≥ 3 on ≥ 600 legs, and the same sign in two halves. Even a pass would not reach live tickets without Blaine lifting the NCAAB ban |
| **NCAAF** | Book open vs close (bowl season); Kalshi spreads/totals vs lead | 307 / 311 games; no Kalshi panel | Open slope 0.84 vs 0.78 (SE 0.2); walk-forward open Platt z −2.1 on 163 games; totals SD open +4.7% | Re-run t3/t4 on the 2027 season with ≥ 600 games. Pass requires walk-forward Brier gain with t ≥ 3. Until then, no rule |
| **MLB** | Book open vs close moneyline and total (2021–25); first-pitch lineup/umpire news horizon | 10,453 games; off-season, no Kalshi legs | Slope 0.96 / 0.93; open Brier +0.00044 (z 1.8); tail rates identical | 2027: log Kalshi MLB quotes at lineup post (~3 h) vs first pitch. Test the gap difference. Pass requires t ≥ 3 on ≥ 1,000 legs |

---

## 5. Impact on each priority

- **Protected star floors (`*PROT` YES).** The mid stays the leg probability at every lead in NBA, the only sport where Protected props exist (CLA-542). No horizon haircut is warranted. The standing rules are unchanged: buy `*PROT` YES only at 96c or above (CLA-276/296), and always keep Protected Picks on.
- **Right-tail breakouts.** The Kalshi quote at 6–24 h is as good as the 10-minute quote. Breakout YES legs gain nothing from waiting, except for real news such as a scratch, which CLA-398 found lifts teammate floors.
- **Independent extreme tail-total and spread boosters.**
  - NO-Over tails are horizon-neutral in all four sports with open lines.
  - Cushions are 0.7–4.7% noisier on the open line. A booster chosen on a line more than 1.5 points (MLB: 0.5 runs) away from the current line must be re-cushioned from the current line (F558-B).
  - This is consistent with W548_TM (do not pair tail-total NO with margin NO in the same MLB or NHL game).
- **Dabble 16-leg accuracy.** No slip timestamps are on disk, so the test cannot run. Because the mid is lead-invariant, building the 16 legs earlier does not cost calibration. The rule to wait for NHL goalie and injury reports (~2:30 PM PT) is about news, not horizon drift, and stays. Every slip is still exactly 16 legs.
  - Plan: log the build time and each leg's line at build and at lock, then test (line moved ≥ 1.5) × miss.
- **Combo multiplier efficiency.**
  - Leg count carries no markup beyond the ask-product curve. Do not add a leg-count or per-sport markup term.
  - Value is set by credit band (CLA-547: credit < 0.60 loses 8–15 pp against need) and by the CLA-079 curve.
  - CLA-187's dollar record still applies: 166 tickets of 31+ legs, $276.87 staked, $0 returned.
- **Pre-bet and post-mortem auditing.** Two process tags, defined in §6:
  - **F558-A:** in-play leg without a LIVE tag.
  - **F558-B:** booster on a moved line.
  - Post-mortems should record the lead and the line age for each leg so that later horizon claims can be tested in NFL, NCAAF and MLB, which today have no panel.

---

## 6. Shadow specification (research only; changes no ticket)

**Feature definitions:**
- `lead_h` = (scheduled start − decision timestamp) in hours. Negative means in play.
- `hz` bucket: `inplay` < 0 ≤ `0-1h` < 1 ≤ `1-3h` < 3 ≤ `3-6h` < 6 ≤ `6-12h` < 12 ≤ `12-24h` < 24 ≤ `24h+`.
- `mid` = (ask + bid)/2 and `width` = ask − bid. `leg_p = mid`, with no horizon offset.
- `line_move` = |book line at decision − latest book line| for tail-total legs.
- `same_game_share` = (n_legs − n_games)/n_legs.
- `pred_ln_markup` = 0.149·(u − ln 20)⁺ + 0.284·(u − ln 300)⁺ + 0.407·(u − ln 3000)⁺, with u = −ln(ask product).

**Flags:**

| Flag | Rule | Evidence | Use |
|---|---|---|---|
| `F558_A_INPLAY_UNTAGGED` | `lead_h < 0` and the ticket tag lacks `LIVE` | NBA −3.4 pp (SE 1.7); CLA-185 −6.2 pp (SE 2.2) | Pre-bet lint warning; post-mortem attribution |
| `F558_B_BOOSTER_LINE_MOVED` | class `tail_total_no` and `line_move` ≥ 1.5 (MLB ≥ 0.5) | Open-anchored under-tails 12/0 NBA, 11/5 NCAAF, 104/74 MLB | Recompute the cushion from the latest line; never widen into a tighter rung on the same game — switch games instead |
| `S558_1_NCAAB_EARLY_FAV` | NCAAB moneyline, mid ≥ 0.90, `lead_h` ≥ 12 | Book open +2.7 pp (z ≈ 2.8); Kalshi 24 h+ +1.7 (SE 1.3) | Shadow label only; NCAAB is excluded from live tickets |

**Shadow-output schema: `cla558.shadow.v1`, one JSONL row per candidate leg**

```json
{"schema":"cla558.shadow.v1","leg_id":"…","ticker":"…","side":"yes|no",
 "sport":"nba|nfl|nhl|ncaab|ncaaf|mlb","market_class":"prot_floor|player_no|tail_total_no|spread|moneyline|other",
 "ask":0.95,"bid":0.93,"mid":0.94,"width":0.02,"leg_p":0.94,
 "lead_h":5.25,"hz":"3-6h","flags":["F558_B_BOOSTER_LINE_MOVED"],"affects_ticket":false}
```

**Ticket rows: `cla558.ticket.v1`**

```json
{"schema":"cla558.ticket.v1","ticket_id":"…","n_legs":30,"n_games":10,"u":5.52,
 "pred_ln_markup":0.62,"same_game_share":0.667,"obs_ln_markup":0.71,"resid":0.09}
```

**Pseudocode** (implemented in `CLA-558_scripts/cla558_horizon_markup_shadow.py`, `--selftest`, never executed):

```
for leg in candidates:
    if leg.sport not in CORE6: skip
    mid = (ask+bid)/2 ; lead_h = (start - decision)/3600
    flags = []
    if lead_h < 0 and "LIVE" not in tag: flags += F558_A
    if class == tail_total_no and |line_now - line_at_pick| >= (0.5 if mlb else 1.5): flags += F558_B
    if sport == ncaab and class == moneyline and mid >= .90 and lead_h >= 12: flags += S558_1
    emit {…, leg_p: mid, flags, affects_ticket: false}
for ticket in tickets:
    emit {u, pred_ln_markup = fixed_curve(u), same_game_share, resid}
```

---

## 7. Promotion criteria

Nothing here is promoted. For any future version:

1. **Pre-registration.** Freeze the rule exactly as written here and count it in `hypothesis_families.jsonl` and the multiple-testing ledger before scoring.
2. **Forward test.** Use only legs dated after the freeze (Dec 27+ is sealed until Blaine releases it). Run chronological walk-forward and report hit rate, gap against mid, Brier against mid, and sample sizes, with SEs clustered by game and by date.
3. **Bar.**
   - Forward t ≥ 3.0 on the pre-registered contrast.
   - The same sign in two disjoint windows.
   - At least the minimum n per sport given in §4.
   - The effect must beat the mid on Brier, not just on gap.
4. **Paper trading first.** Single-contract paper trades, never a ticket rule, until Blaine has seen the result and said yes. Keep one untouched holdout window.
5. **Hard rules that no promotion can relax:**
   - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
   - No NCAAB legs on live tickets.
   - Dabble slips are exactly 16 legs.
   - If the safer ceiling rung is capped, switch players.
   - Stakes are in dollars.

---

## 8. Multiple-testing ledger entry

```json
{"id":"CLA-558","date":"2026-12-28","family":"horizon_calibration_and_leg_count_markup_cross_sport",
 "looks":150,"bonferroni_z":3.6,
 "tables":["t1 32 cells","t2 13","wf by sport 9","t3 ~24","t4/t4b ~24","spreads 2","t5 ~17","t6 5","t7 15","halves 8"],
 "best":[{"what":"NCAAB open favs >=90% hit - open","z":2.8,"wf":"fails (open Platt +0.00049)"},
         {"what":"NCAAF open Platt WF","z":-2.1,"n":163},
         {"what":"NHL tickets ln n markup","z":2.6,"after same-game share":0.3}],
 "promotions":0,"shadow":["F558_A","F558_B","S558_1"],"status":"closed for horizon and leg-count terms"}
```

Family status: **closed** for horizon-specific calibration and for leg-count or per-sport markup terms. The same conclusion is now reached by pooled tests (CLA-185, CLA-187) and by sport-split tests (CLA-558).

---

## 9. Red-team (Maya) notes

- **Survivorship in t1.** As-of rows exist only for legs that were quoted at the checkpoint. The 24 h+ rows (191 NBA, 149 NCAAB) are legs listed early, which tend to be marquee games. Treat those cells as descriptive.
- **NCAAB side choice.** `analysis_2027.jsonl` defines the favourite by the close. Re-picking by open removes the look-ahead for the side, but the power-devig close and the open use different devig methods (the open field is `p_fav_open`; its devig method is not documented). Part of the 1.26 slope may come from devig method rather than horizon. The close-vs-open Brier gap (+0.00104, SE 0.00087) is not significant by itself.
- **Markup collinearity.** Same-game share correlates with u, because more legs per game means more legs overall and a lower ask product. The in-sample z of 4–5 on same-game share is mostly u leaking. The walk-forward table is the honest test, and it is null.
- **Under-tail discordance is mechanical.** It follows from the line move by construction. It shows the move was informative (the close is better), not that the open is a mispriced booster.
- **Unmeasured sports.** NFL, NCAAF and MLB have no Kalshi horizon panel, so "transfers" for them rests on sportsbook open vs close only. Kalshi fill and microstructure could differ; §4 gives the plan to measure it.
- **In-play deficit is a window effect.** Sibling CLA-556 (`cla-556_cross_sport_transfer_source_status_this_run.md` §6.2–6.3, landed 02:22 PT during this run) finds the after-start deficit only in Dec 16–26, absent in Oct–Nov and Dec 1–15, and null walk-forward (Δ Brier −0.00003). F558-A is therefore a **process control** (legs bought without pre-game inputs; the pre-bet audit already blocks "game already started"), not an accuracy veto. This agrees with the NBA −3.4 pp cell here, which pools all of December.
- **Holdout.** No row dated Dec 27 or later was read. NCAAF `gx.jsonl` ends Dec 26 and the tracker ends Dec 25.

---

## 10. Reproduce

Each table in §3 is one inline jq program over the inputs listed in `CLA-558_scripts/README.md`, which also gives golden values and traps. Run from the repo root with absolute paths. Do not chain commands with `;` in the parallel runner. Use `t4b_totals_discordance.jsonl`, not the `halves` field of `t4_totals_open_close.jsonl`, which has a known bug.
